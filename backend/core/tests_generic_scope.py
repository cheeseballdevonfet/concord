"""GENERIC-SCOPE-1 and MERGE-SLAB-1 (2026-10-26), both found while writing
the user guide.

GENERIC-SCOPE-1: a statement read with no insurer layout ("Generic") was
checked against the WHOLE month, so one insurer's file held every other
insurer's record as "not in the statement" and replaced its earlier
verdict. Now a Generic statement checks only the insurers its rows name.

MERGE-SLAB-1: the merge refusal told the user to remove a slab assignment
on a drawer that has no such button, and an ARCHIVED assignment (history)
blocked the merge too. Now only a live one blocks, with honest words, and
archived ones go into the merge's audit record.

Fixtures are SYNTHETIC.
"""
from django.test import TestCase

from core import models, partners, recon
from core.tests_ingestion import seed_partner
from core.tests_recon import build_mis_xlsx
from core.tests_recon_scope import JUL, stmt, two_insurer_book


def _items(run):
    return {i.commission_record_id: i for i in
            models.ReconciliationItem.objects.filter(run=run)}


class GenericScopeTests(TestCase):

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()

    def _generic(self, rows):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(run, build_mis_xlsx(rows),
                                 recon.scope_for_run(JUL, None), mapping=None)
        return run

    def test_a_generic_file_of_one_insurer_checks_only_that_insurer(self):
        run = self._generic(
            [('POL-A1', 'Acme General Insurance Ltd', '10000.00', '2500.00')])
        items = _items(run)
        self.assertIn(self.rec_a.id, items)
        self.assertNotIn(self.rec_b.id, items)

    def test_another_insurers_earlier_verdict_stands(self):
        run_b = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(run_b, stmt('POL-B1', '5000.00', '1500.00'),
                                 recon.scope_for_run(JUL, self.map_b),
                                 mapping=self.map_b)
        before = _items(run_b)[self.rec_b.id].match_result
        self._generic([('POL-A1', 'Acme General Insurance Ltd', '10000.00', '2500.00')])
        latest = (models.ReconciliationItem.objects
                  .filter(commission_record=self.rec_b).order_by('-id').first())
        self.assertEqual(latest.run_id, run_b.id)
        self.assertEqual(latest.match_result, before)

    def test_a_generic_file_naming_both_insurers_checks_both(self):
        run = self._generic([
            ('POL-A1', 'Acme General Insurance Ltd', '10000.00', '2500.00'),
            ('POL-B1', 'Beta Assurance Company Ltd', '5000.00', '1500.00')])
        self.assertEqual(set(_items(run)), {self.rec_a.id, self.rec_b.id})

    def test_a_file_naming_no_known_insurer_checks_nothing(self):
        run = self._generic([('POL-A1', 'Nobody Insurance', '10000.00', '2500.00')])
        self.assertEqual(_items(run), {})

    def test_a_pinned_layout_is_unchanged(self):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(run, stmt('POL-A1', '10000.00', '2500.00'),
                                 recon.scope_for_run(JUL, self.map_a),
                                 mapping=self.map_a)
        self.assertEqual(set(_items(run)), {self.rec_a.id})


class MergeSlabTests(TestCase):

    def setUp(self):
        self.keep = seed_partner('Keep Firm Private Limited')
        self.dup = seed_partner('Keep Firm Pvt Ltd')
        self.slab = (models.PartnerSlab.objects.first()
                     or models.PartnerSlab.objects.create(code='T1', label='Test slab'))

    def _assign(self, archived):
        return models.PartnerSlabAssignment.objects.create(
            partner=self.dup, slab=self.slab, effective_month='2026-07-01',
            is_archived=archived)

    def test_an_archived_assignment_does_not_block_and_is_recorded(self):
        self._assign(archived=True)
        self.assertEqual(partners.merge_blockers(self.dup, self.keep), [])
        out = partners.merge_partner(self.dup, self.keep)
        self.assertEqual(len(out['archived_slab_assignments']), 1)
        self.assertEqual(out['archived_slab_assignments'][0]['slab'], self.slab.code)
        self.assertFalse(models.Partner.objects.filter(pk=self.dup.pk).exists())

    def test_a_live_assignment_blocks_with_honest_words(self):
        self._assign(archived=False)
        blockers = partners.merge_blockers(self.dup, self.keep)
        self.assertEqual(len(blockers), 1)
        self.assertIn('active slab assignment', blockers[0])
        self.assertIn('no button', blockers[0])
        self.assertNotIn('on its drawer', blockers[0])
        with self.assertRaises(ValueError):
            partners.merge_partner(self.dup, self.keep)
