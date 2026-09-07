"""AUD-P1-005 (s107 follow-on 45): the data migrations that touch stored
money and identity are exercised, not just applied.

0029 (PAY-2) strips the Excel text marker from stored policy numbers and
recomputes dedup_key in the same RunPython, and ABORTS before any write if
the strip would collapse two policies into one key or a stored key does not
describe its own number. Until now nothing ran it: the ledger rehearsed the
abort clause read-only. 0037 (this sprint) rounds the sub-paise tails the
staging rows carried, reading the RAW value.

HOW. 0029's backwards raises on purpose (irreversible), so the test database
cannot be rolled back below it; the migration module is loaded by path and
its `forwards(apps, schema_editor)` is run against the CURRENT tables with
rows seeded in the PRE-migration shape (a marked number, an old-rule key,
written with .update() so Policy.save cannot recompute the key). That is the
function the migration runs, on the same model API, with the same refusals.

Fixtures SYNTHETIC.
"""
import importlib.util
import os
from decimal import Decimal
from types import SimpleNamespace

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase

import core
from core import models
from core.tests_recon import make_insurer, make_partner, make_policy


def load_migration(name):
    path = os.path.join(os.path.dirname(core.__file__), 'migrations',
                        name + '.py')
    spec = importlib.util.spec_from_file_location('core.migrations.' + name,
                                                  path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def raw_column(table, pk, column):
    with connection.cursor() as cur:
        cur.execute('SELECT %s FROM %s WHERE id = %%s' % (column, table), [pk])
        value = cur.fetchone()[0]
    return None if value is None else Decimal(str(value))


class Migration0029Tests(TestCase):
    def setUp(self):
        self.mig = load_migration('0029_strip_policy_no_text_marker')
        self.ins = make_insurer()
        self.partner = make_partner()

    def _marked_policy(self, marked, key_number=None):
        """A policy in the pre-0029 shape: a marked number and a key whose
        number part still carries the mark (the old normalize rule)."""
        policy = make_policy(self.partner, self.ins, policy_no=marked)
        parts = policy.dedup_key.split('|')
        parts[1] = key_number if key_number is not None else marked.upper()
        models.Policy.objects.filter(pk=policy.pk).update(
            dedup_key='|'.join(parts))
        policy.refresh_from_db()
        return policy

    def test_forwards_strips_the_number_and_recomputes_the_key_together(self):
        policy = self._marked_policy('`B6186758')
        batch = models.IngestionBatch.objects.create(
            cycle_month=policy.issue_date, source=models.PolicySource.UPLOAD)
        row = models.IngestionRow.objects.create(
            batch=batch, source_row_number=2, policy_no='`B6186758',
            dedup_key=policy.dedup_key, status=models.IngestionRowStatus.VALID)
        self.assertIn('`', policy.dedup_key)
        self.mig.forwards(apps, None)
        policy.refresh_from_db()
        row.refresh_from_db()
        self.assertEqual(policy.policy_no, 'B6186758')
        self.assertEqual(policy.dedup_key.split('|')[1], 'B6186758')
        self.assertEqual(row.policy_no, 'B6186758')
        self.assertEqual(row.dedup_key, policy.dedup_key)

    def test_a_collision_aborts_before_any_write(self):
        marked = self._marked_policy('`ABC123')
        clean = make_policy(self.partner, self.ins, policy_no='ABC123')
        self.assertNotEqual(marked.dedup_key, clean.dedup_key)
        with self.assertRaises(ValidationError) as ctx:
            self.mig.forwards(apps, None)
        self.assertIn('collapse', str(ctx.exception))
        marked.refresh_from_db()
        self.assertEqual(marked.policy_no, '`ABC123')      # nothing changed
        self.assertIn('`', marked.dedup_key)

    def test_a_key_that_does_not_describe_its_number_aborts(self):
        drifted = self._marked_policy('`XYZ9', key_number='SOMETHING-ELSE')
        with self.assertRaises(ValidationError) as ctx:
            self.mig.forwards(apps, None)
        self.assertIn('does not describe', str(ctx.exception))
        drifted.refresh_from_db()
        self.assertEqual(drifted.policy_no, '`XYZ9')

    def test_a_clean_database_is_left_alone(self):
        clean = make_policy(self.partner, self.ins, policy_no='CLEAN1')
        before = (clean.policy_no, clean.dedup_key)
        self.mig.forwards(apps, None)
        clean.refresh_from_db()
        self.assertEqual((clean.policy_no, clean.dedup_key), before)


class Migration0037Tests(TestCase):
    def setUp(self):
        self.mig = load_migration('0037_money_precision_gst_note')
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=models.Policy._meta.get_field('issue_date')
            .to_python('2026-07-01'), source=models.PolicySource.UPLOAD)

    def _run(self):
        # The migration reads schema_editor.connection and nothing else.
        self.mig.quantize_stored_money(
            apps, SimpleNamespace(connection=connection))

    def test_the_stored_tails_are_rounded_half_up_in_place(self):
        # Seeded through the ORM on purpose: Django 5.2 does not quantize a
        # DecimalField on write, which is exactly how the tails got in.
        row = models.IngestionRow.objects.create(
            batch=self.batch, source_row_number=2, policy_no='T-1',
            status=models.IngestionRowStatus.VALID,
            net_premium=Decimal('422281.355932203'),
            sum_insured=Decimal('100.005'))
        policy = make_policy(self.partner, self.ins, policy_no='T-1',
                             net_premium='12446.4449')
        if connection.vendor == 'sqlite':     # Postgres rounds on write
            self.assertEqual(
                raw_column('core_ingestionrow', row.pk, 'net_premium'),
                Decimal('422281.355932203'))
        self._run()
        self.assertEqual(raw_column('core_ingestionrow', row.pk, 'net_premium'),
                         Decimal('422281.36'))
        self.assertEqual(raw_column('core_ingestionrow', row.pk, 'sum_insured'),
                         Decimal('100.01'))                   # HALF_UP
        self.assertEqual(raw_column('core_policy', policy.pk, 'net_premium'),
                         Decimal('12446.44'))

    def test_the_insurer_statement_rows_are_swept_too(self):
        run = models.ReconciliationRun.objects.create(
            cycle_month=self.batch.cycle_month)
        mis = models.InsurerMisRow.objects.create(
            run=run, source_row_number=2, policy_no='M-1',
            status=models.InsurerMisRowStatus.UNMATCHED,
            insurer_premium=Decimal('100.005'),
            incoming_commission=Decimal('25.004'))
        self._run()
        self.assertEqual(raw_column('core_insurermisrow', mis.pk,
                                    'insurer_premium'), Decimal('100.01'))
        self.assertEqual(raw_column('core_insurermisrow', mis.pk,
                                    'incoming_commission'), Decimal('25.00'))

    def test_a_2dp_value_and_a_null_are_untouched(self):
        row = models.IngestionRow.objects.create(
            batch=self.batch, source_row_number=3, policy_no='T-2',
            status=models.IngestionRowStatus.VALID,
            net_premium=Decimal('100.00'), sum_insured=None)
        self._run()
        self.assertEqual(raw_column('core_ingestionrow', row.pk, 'net_premium'),
                         Decimal('100.00'))
        self.assertIsNone(raw_column('core_ingestionrow', row.pk,
                                     'sum_insured'))

    def test_the_sweep_is_idempotent(self):
        row = models.IngestionRow.objects.create(
            batch=self.batch, source_row_number=4, policy_no='T-3',
            status=models.IngestionRowStatus.VALID,
            net_premium=Decimal('0.125'))
        self._run()
        first = raw_column('core_ingestionrow', row.pk, 'net_premium')
        self._run()
        self.assertEqual(first, Decimal('0.13'))
        self.assertEqual(raw_column('core_ingestionrow', row.pk, 'net_premium'),
                         first)
