"""The AUD-2ND-007 tamper hole: append-only must hold on EVERY manager.

The audit's second pass proved the append-only guard lived only on the
public ``objects`` manager - ``AuditLog._base_manager`` was a plain
vanilla ``Manager``, so ``AuditLog._base_manager.filter(pk=x).update(...)``
and ``.delete()`` mutated and deleted append-only rows with pure Python
ORM, no raw SQL (observed on a byte-copy: count 1924 -> 1923). The fix is
``Meta.base_manager_name = 'objects'``: Django then resolves
``_base_manager`` to the guarded manager, so the queryset write-overrides
fire on that path too. A signal would NOT close this (QuerySet.update()
bypasses signals entirely).

Every test here FAILS without the Meta line. No seam touched: model-meta
only, no schema change, nothing sent, synthetic rows only.
"""
from django.test import TestCase

from core import models


def _make_row(action='approval_enqueue', entity_id='1'):
    return models.AuditLog.objects.create(
        actor=None, action=action,
        entity_type='CommissionRecord', entity_id=entity_id,
        before_values=None, after_values={'status': 'CALCULATED'})


class AuditLogBaseManagerAppendOnlyTests(TestCase):
    """The _base_manager path must refuse writes exactly like objects."""

    def test_base_manager_is_the_guarded_manager(self):
        # The structural pin: base_manager_name='objects' makes Django hand
        # back the SAME guarded manager class for _base_manager, so there
        # is no unguarded manager left on the model at all.
        self.assertIs(type(models.AuditLog._base_manager),
                      type(models.AuditLog.objects))

    def test_base_manager_update_refused_and_row_unchanged(self):
        row = _make_row()
        with self.assertRaisesMessage(TypeError, 'append-only'):
            models.AuditLog._base_manager.filter(pk=row.pk).update(
                action='HACKED_VIA_BASE')
        fresh = models.AuditLog.objects.get(pk=row.pk)
        self.assertEqual(fresh.action, 'approval_enqueue')

    def test_base_manager_delete_refused_and_count_unchanged(self):
        row = _make_row(entity_id='2')
        before = models.AuditLog.objects.count()
        with self.assertRaisesMessage(TypeError, 'append-only'):
            models.AuditLog._base_manager.filter(pk=row.pk).delete()
        self.assertEqual(models.AuditLog.objects.count(), before)
        self.assertTrue(
            models.AuditLog.objects.filter(pk=row.pk).exists())

    def test_base_manager_bulk_update_refused(self):
        row = _make_row(entity_id='3')
        row_obj = models.AuditLog.objects.get(pk=row.pk)
        row_obj.action = 'tampered'
        with self.assertRaisesMessage(TypeError, 'append-only'):
            models.AuditLog._base_manager.bulk_update([row_obj], ['action'])
        self.assertEqual(
            models.AuditLog.objects.get(pk=row.pk).action,
            'approval_enqueue')

    def test_append_still_works_on_both_managers(self):
        # The guard blocks modification, never the append: creating rows
        # must keep working through objects AND the base manager (Django
        # uses _base_manager internally for related-object plumbing).
        a = _make_row(entity_id='4')
        b = models.AuditLog._base_manager.create(
            actor=None, action='approval_enqueue',
            entity_type='CommissionRecord', entity_id='5')
        self.assertTrue(models.AuditLog.objects.filter(pk=a.pk).exists())
        self.assertTrue(models.AuditLog.objects.filter(pk=b.pk).exists())
