"""PROD-DATA-MOVE-1: the dump a database move starts from.

scripts/migration_dump.py reads the current database once, inside one
read-only transaction, and writes a fixture, a row-by-row snapshot and the
facts about them. These tests hold that it never writes into the repository
and that what it writes agrees with the database.
"""
import importlib.util
import json
import os
import tempfile
from unittest import mock

from django.conf import settings
from django.test import TestCase

from core import models

ROOT = os.path.dirname(settings.BASE_DIR)
SCRIPT = os.path.join(ROOT, 'scripts', 'migration_dump.py')


def load():
    spec = importlib.util.spec_from_file_location('migration_dump', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MigrationDumpTests(TestCase):

    def setUp(self):
        self.dump = load()

    def test_it_refuses_to_write_real_data_into_the_repository(self):
        inside = os.path.join(ROOT, 'client_data', 'dump-here')
        with mock.patch('sys.argv', ['migration_dump.py', '--out', inside]):
            with self.assertRaises(SystemExit) as caught:
                self.dump.main()
        self.assertIn('REFUSED', str(caught.exception))
        self.assertFalse(os.path.exists(inside))

    def test_it_refuses_a_folder_that_already_holds_something(self):
        with tempfile.TemporaryDirectory() as out:
            open(os.path.join(out, 'old.txt'), 'w').close()
            with mock.patch('sys.argv', ['migration_dump.py', '--out', out]):
                with self.assertRaises(SystemExit) as caught:
                    self.dump.main()
        self.assertIn('not empty', str(caught.exception))

    def test_what_it_writes_agrees_with_the_database(self):
        models.User.objects.create_user('asha', password='secretpw123',
                                        role=models.Role.ADMIN)
        models.Insurer.objects.create(canonical_name='Synthetic General')
        with tempfile.TemporaryDirectory() as out:
            meta = self.dump.take(out)
            names = sorted(os.listdir(out))
            snapshot = json.load(open(os.path.join(out, 'snapshot.json'),
                                      encoding='utf-8'))
            fixture = open(os.path.join(out, 'concord_dump.xml'),
                           encoding='utf-8').read()
        self.assertEqual(names,
                         ['concord_dump.xml', 'meta.json', 'snapshot.json'])
        self.assertEqual(meta['row_counts']['core.User'], 1)
        self.assertEqual(meta['row_counts']['core.Insurer'], 1)
        self.assertEqual(len(snapshot['tables']['core_insurer']), 1)
        self.assertIn('Synthetic General', fixture)
        self.assertTrue(meta['last_core_migration'].startswith('00'))
        # Sessions, content types and permissions are not data to move.
        for label in ('sessions.Session', 'contenttypes.ContentType',
                      'auth.Permission'):
            self.assertNotIn(label, meta['row_counts'])
        self.assertNotIn('model="sessions.session"', fixture)
        self.assertNotIn('model="auth.permission"', fixture)
        # The password itself never leaves; only its hash is in the fixture.
        self.assertNotIn('secretpw123', fixture)
