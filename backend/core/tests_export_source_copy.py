"""The source copy for BeyondSure's GitHub carries code, never internal notes.

`scripts/export_source_copy.py` is an allow list. These tests hold the line on
what it lets through, against the files the repo really tracks.
"""
import importlib.util
import os
import subprocess

from django.conf import settings
from django.test import SimpleTestCase

ROOT = os.path.dirname(settings.BASE_DIR)
SCRIPT = os.path.join(ROOT, 'scripts', 'export_source_copy.py')


def load_export():
    spec = importlib.util.spec_from_file_location('export_source_copy', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TheAllowList(SimpleTestCase):

    def setUp(self):
        self.export = load_export()

    def test_internal_notes_stay_out(self):
        for name in ('correspondence/README.md', 'docs/WORKLOG.md',
                     'docs/DECISIONS.md', 'docs/FIX_DOSSIER.md',
                     'docs/CLIENT_ANSWER_INDEX.jsonl',
                     'docs/BRD_PARTNER_INTEGRATION_FEASIBILITY.md',
                     'docs/audit-2026-08/FINDINGS.jsonl', 'CLAUDE.md',
                     'PROPOSAL.md', '.claude/settings.json',
                     '.github/workflows/ci.yml', 'client_data/any.xlsx',
                     'scripts/preship.py', 'scripts/s112_answers_apply.py',
                     'scripts/hosted_apply.ps1'):
            self.assertFalse(self.export.selected(name), name)

    def test_a_new_file_outside_the_list_stays_out(self):
        self.assertFalse(self.export.selected('docs/new_internal_note.txt'))
        self.assertFalse(self.export.selected('scripts/new_one_off_act.py'))
        self.assertFalse(self.export.selected('notes.txt'))

    def test_the_code_goes_in(self):
        for name in ('backend/manage.py', 'backend/core/engine.py',
                     'frontend/package.json', 'render.yaml',
                     'docs/handover/TECH_STACK.md',
                     'scripts/render_build.sh'):
            self.assertTrue(self.export.selected(name), name)

    def test_tests_of_the_left_out_gates_stay_out(self):
        for name in self.export.DENY_FILES:
            self.assertTrue(name.startswith('backend/core/tests_'), name)
            self.assertFalse(self.export.selected(name), name)

    def test_nothing_tracked_under_correspondence_gets_through(self):
        tracked = subprocess.run(['git', 'ls-files'], cwd=ROOT, check=True,
                                 capture_output=True, text=True).stdout
        taken = [n for n in tracked.splitlines() if self.export.selected(n)]
        self.assertTrue(taken)
        self.assertEqual(
            [n for n in taken if not n.startswith(('backend/', 'frontend/'))
             and n not in self.export.ALLOW_FILES
             and not n.startswith('docs/handover/')], [])
        self.assertEqual(
            [n for n in taken if n.startswith('correspondence/')], [])

    def test_every_allow_listed_file_exists(self):
        for name in self.export.ALLOW_FILES:
            self.assertTrue(os.path.exists(os.path.join(ROOT, name)), name)

    def test_the_line_it_patches_is_still_there(self):
        name, old, _new = self.export.SKIP_IF_ABSENT
        with open(os.path.join(ROOT, name), encoding='ascii') as fh:
            self.assertEqual(fh.read().count(old), 1)
