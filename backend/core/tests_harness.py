"""FEGATE-1's last part (s107 follow-on 38): the harness has tests of its
own, so fix_proof can red-prove the scripts every turn depends on.

Each script is loaded BY PATH from this file's own repo root - so inside
fix_proof's throwaway worktree the copy under test is the worktree's (the
reverted one), never the caller's checkout. Only PURE helpers are exercised:
nothing here runs git, a subprocess, the suite, or touches a database. The
db_backup raw-copy test builds its own sqlite file in a temp dir.

Seams: (a) nothing computes money; (b) nothing is sent; (c) no real
database is opened.
"""
import importlib.util
import os
import sqlite3
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[2]


def _load(name):
    path = ROOT / 'scripts' / (name + '.py')
    spec = importlib.util.spec_from_file_location('harness_probe_' + name,
                                                  str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FixProofWatchTests(SimpleTestCase):
    """The gate watches backend/ AND the named harness - by name, so one-off
    act scripts and freeze_region stay out."""

    def setUp(self):
        self.fp = _load('fix_proof')

    def test_the_standing_harness_is_watched_by_name(self):
        for rel in ('scripts/fix_proof.py', 'scripts/preship.py',
                    'scripts/db_backup.py', 'scripts/audit_log.py',
                    'scripts/doc_consistency.py', 'scripts/behavior_gate.py'):
            self.assertIn(rel, self.fp.WATCHED_HARNESS, rel)
            self.assertTrue(self.fp.watched(rel), rel)
        for rel in self.fp.WATCHED_HARNESS:
            self.assertTrue((ROOT / rel).exists(), rel)

    def test_acts_and_freeze_region_are_not(self):
        for rel in ('scripts/freeze_region.py', 'scripts/motorcat1.py',
                    'scripts/pa1_apply.py', 'scripts/godigit_2wtp.py',
                    'scripts/hosted_apply.ps1', 'frontend/src/main.tsx'):
            self.assertNotIn(rel, self.fp.WATCHED_HARNESS, rel)
            self.assertFalse(self.fp.watched(rel), rel)

    def test_backend_is_watched_by_prefix_and_backslashes_count(self):
        self.assertTrue(self.fp.watched('backend/core/engine.py'))
        self.assertTrue(self.fp.watched('backend\\core\\engine.py'))
        self.assertTrue(self.fp.watched('scripts\\fix_proof.py'))
        self.assertEqual(self.fp.WATCH_PREFIX, 'backend/')


class FixProofHelperTests(SimpleTestCase):
    def setUp(self):
        self.fp = _load('fix_proof')

    def test_comment_and_docstring_edits_are_not_behavioural(self):
        before = 'def f(x):\n    """old"""\n    return x + 1\n'
        after = ('# a comment\ndef f(x):\n    """new words"""\n'
                 '    return x + 1   # trailing\n')
        self.assertFalse(self.fp.behaviourally_changed(before, after))
        self.assertTrue(self.fp.behaviourally_changed(
            before, before.replace('x + 1', 'x + 2')))
        self.assertTrue(self.fp.behaviourally_changed(None, before))
        self.assertTrue(self.fp.behaviourally_changed(before, None))

    def test_unparseable_source_falls_back_to_text_compare(self):
        self.assertIsNone(self.fp.semantic_dump('def )('))
        self.assertTrue(self.fp.behaviourally_changed('def )(', 'def )()('))
        self.assertFalse(self.fp.behaviourally_changed('def )(', 'def )('))

    def test_test_functions_counts_assertions_per_test(self):
        src = ('class T:\n'
               '    def test_a(self):\n'
               '        self.assertEqual(1, 1)\n'
               '        assert True\n'
               '        if False:\n'
               '            raise ValueError()\n'
               '    def helper(self):\n'
               '        self.assertTrue(1)\n'
               '    def test_b(self):\n'
               '        pass\n')
        fns = self.fp.test_functions(src)
        self.assertEqual(set(fns), {'T.test_a', 'T.test_b'})
        self.assertEqual(fns['T.test_a'][1], 3)
        self.assertEqual(fns['T.test_b'][1], 0)
        self.assertEqual(self.fp.test_functions(None), {})
        self.assertEqual(self.fp.test_functions('def )('), {})

    def test_every_statement_file_reader_is_on_the_money_path(self):
        # XLS-XLSB-1: what a statement reader returns is the premium and
        # commission reconciliation compares. A reader left off the list
        # could change with no dossier entry.
        for reader in ('backend/core/misfile.py',
                       'backend/core/misbinary.py'):
            self.assertIn(reader, self.fp.MONEY_PATH)

    def test_every_writer_of_a_pricing_base_is_on_the_money_path(self):
        # s107 follow-on 46: MONEY_PATH decides which changes owe a dossier
        # entry, and it is hand-maintained. A module that WRITES a figure
        # the engine prices ON belongs on it. This SCANS core for the two
        # shapes a reader can see - `x.net_premium = ...` and
        # `.create/.update/.bulk_update(net_premium=...)` - so a NEW writer
        # added tomorrow and left off the list turns this red. (The refuter
        # round's find: the first version hardcoded two names and could
        # never catch a third.) A module that writes through setattr is
        # invisible to any such scan, so the one we have is named below.
        import ast
        import pathlib
        bases = {'net_premium', 'od_amount'}
        core = pathlib.Path(__file__).resolve().parent
        money = set(self.fp.MONEY_PATH)
        scanned = set()
        for path in sorted(core.glob('*.py')):
            if path.name.startswith('tests'):
                continue
            tree = ast.parse(path.read_text(encoding='utf-8',
                                            errors='replace'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if (isinstance(target, ast.Attribute)
                                and target.attr in bases):
                            scanned.add('backend/core/' + path.name)
                if (isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr in ('create', 'update',
                                               'bulk_update')):
                    for kw in node.keywords:
                        if kw.arg in bases:
                            scanned.add('backend/core/' + path.name)
        self.assertIn('backend/core/ingestion.py', scanned,
                      'the scan no longer sees the front door - fix the scan')
        self.assertEqual(sorted(scanned - money), [],
                         'these write a pricing base and are NOT on '
                         'MONEY_PATH')
        # The setattr writer, named because no scan can see it.
        self.assertIn('backend/core/premium_corrections.py', money)
        # ADJ-1 (s109 follow-on 4): the adjustments service writes NO
        # pricing base - it is money with no policy row behind it, whose
        # figures are derived at the run site and whose RELEASE it alone
        # opens - so no scan can see it either. Named, like the one above.
        self.assertIn('backend/core/adjustments.py', money)
        # And the guard modules, which only READ, are deliberately NOT on it.
        for reader in ('backend/core/zero_premium_guard.py',
                       'backend/core/twin_premium_guard.py',
                       'backend/core/policy_facts.py'):
            self.assertNotIn(reader, money, reader)

    def test_the_adjustment_line_linker_is_on_the_money_path(self):
        # s109 follow-on 7 (ADJ-1 build note 4): the module that decides which
        # released adjustment lines a payout prints, and LINKS them, steers
        # what a batch foots - money-steering by construction. Scanned by the
        # quoted audit action only a linker writes, so a second linker added
        # tomorrow and left off the list turns this red.
        import pathlib
        core = pathlib.Path(__file__).resolve().parent
        linkers = {'backend/core/' + path.name for path in core.glob('*.py')
                   if not path.name.startswith('tests')
                   and "'adjustment_applied'" in path.read_text(
                       encoding='utf-8', errors='replace')}
        self.assertIn('backend/core/adjustment_lines.py', linkers,
                      'the scan no longer sees the linker - fix the scan')
        self.assertEqual(sorted(linkers - set(self.fp.MONEY_PATH)), [],
                         'these link adjustment lines and are NOT on '
                         'MONEY_PATH')

    def test_whoever_derives_the_renewal_hold_is_on_the_money_path(self):
        # s113 (LATE-RELEASE-1): payout_carry decides WHICH payout pays a
        # record and which cycle's 50% rule a carried record is split under
        # - it calls the hold derivation with a composition it chose. Any
        # module that calls derive_holds chooses that composition, so the
        # scan is for the call: a second caller added tomorrow and left off
        # the list turns this red.
        import pathlib
        core = pathlib.Path(__file__).resolve().parent
        callers = {'backend/core/' + path.name for path in core.glob('*.py')
                   if not path.name.startswith('tests')
                   and 'derive_holds(' in path.read_text(
                       encoding='utf-8', errors='replace')}
        self.assertIn('backend/core/payout_carry.py', callers,
                      'the scan no longer sees the carry - fix the scan')
        self.assertEqual(sorted(callers - set(self.fp.MONEY_PATH)), [],
                         'these derive the renewal hold and are NOT on '
                         'MONEY_PATH')

    def test_a_bold_section_header_parses_as_the_section(self):
        # s109 follow-on 4 (refuter): seven dossier entries wrote the five
        # headers in bold and parse_dossier read them as 0 of 5 sections;
        # they passed only through an OLDER entry covering the same file.
        import textwrap
        body = textwrap.dedent("""\
            ## 2026-01-01 (probe) - a bold entry

            FILES: backend/core/probe.py

            **1. THE GENERAL RULE.** A rule stated in more than twenty-five characters here.

            **2. ADJACENT INPUTS.** A measured table, in more than twenty-five characters.

            **3. THE SAME VALUE ELSEWHERE.** Nowhere else, said in enough characters.

            **4. SURVIVES REGENERATION.** It survives, said in enough characters here.

            **5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?** It holds, in enough words.

            RED PROOF: reverting probe.py turns the probe test RED.
            """)
        tmp = tempfile.NamedTemporaryFile('w', suffix='.md', delete=False,
                                          encoding='ascii')
        tmp.write(body)
        tmp.close()
        keep = self.fp.DOSSIER
        self.fp.DOSSIER = tmp.name
        try:
            entries = [e for e in self.fp.parse_dossier()
                       if 'backend/core/probe.py' in e['files']]
        finally:
            self.fp.DOSSIER = keep
            os.unlink(tmp.name)
        self.assertEqual(len(entries), 1)
        self.assertEqual(sorted(entries[0]['sections']),
                         sorted(name for name, _ in self.fp.SECTIONS))
        for name in entries[0]['sections']:
            self.assertGreaterEqual(len(entries[0]['sections'][name]), 25, name)

    def test_a_money_path_file_with_no_dossier_entry_fails(self):
        results = []
        self.fp.check_dossier(['backend/core/never_written_money.py'], results)
        self.assertEqual(len(results), 1)
        ok, name, detail = results[0]
        self.assertFalse(ok)
        self.assertIn('never_written_money.py', name)
        self.assertIn('NO DOSSIER ENTRY', detail)


class DbBackupLagTests(SimpleTestCase):
    """FM-15: a database that lags the code is never dumpdata'd into a
    failure - sqlite is raw-copied, Postgres is refused, current is dumped."""

    def setUp(self):
        self.db = _load('db_backup')

    def test_the_plan_for_each_state(self):
        self.assertEqual(self.db.schema_lag_plan([], True), ('dump', ''))
        self.assertEqual(self.db.schema_lag_plan([], False), ('dump', ''))
        kind, why = self.db.schema_lag_plan(
            ['core.0036_payoutbatch_total_recovered_gap_s5a_r2'], True)
        self.assertEqual(kind, 'raw-copy')
        self.assertIn('0036_payoutbatch_total_recovered', why)
        self.assertIn('RAW FILE COPY', why)
        kind, why = self.db.schema_lag_plan(['core.0036_x'], False)
        self.assertEqual(kind, 'refuse')
        self.assertIn('REFUSED', why)
        self.assertIn('Nothing was written', why)

    def test_raw_copy_is_integrity_checked_and_row_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'source.sqlite3'
            conn = sqlite3.connect(str(src))
            conn.execute('create table core_thing (id integer primary key, '
                         'name text)')
            conn.executemany('insert into core_thing (name) values (?)',
                             [('a',), ('b',), ('c',)])
            conn.execute('create table empty_one (id integer primary key)')
            conn.commit()
            # The user asked for a .json (the dumpdata habit); the copy is a
            # .sqlite3 beside it, never a json that is not one.
            dst, integrity, counts, mismatches = self.db.raw_copy(
                src, Path(tmp) / 'out' / 'backup.json')
            self.assertEqual(dst.suffix, '.sqlite3')
            self.assertTrue(dst.exists())
            self.assertEqual(integrity, 'ok')
            self.assertEqual(counts, {'core_thing': 3, 'empty_one': 0})
            self.assertEqual(mismatches, [])
            # The copy is a real database with the same rows.
            copy = sqlite3.connect(str(dst))
            self.assertEqual(
                [r[0] for r in copy.execute(
                    'select name from core_thing order by id')],
                ['a', 'b', 'c'])
            copy.close()
            conn.close()


class AuditLogRemediationTests(SimpleTestCase):
    def setUp(self):
        self.al = _load('audit_log')

    def test_needs_action_reads_the_remediation(self):
        base = {'verdict': 'CONFIRMED'}
        self.assertTrue(self.al.needs_action(dict(base)))
        self.assertTrue(self.al.needs_action(dict(base, remediation='')))
        self.assertTrue(self.al.needs_action(dict(base, remediation='OPEN')))
        self.assertTrue(self.al.needs_action(dict(base, remediation='CLIENT')))
        self.assertTrue(self.al.needs_action(
            dict(base, remediation='PARTIAL <commit>')))
        self.assertFalse(self.al.needs_action(
            dict(base, remediation='FIXED abc1234')))
        self.assertFalse(self.al.needs_action(
            dict(base, remediation='ACCEPTED D-20')))
        self.assertFalse(self.al.needs_action({'verdict': 'REFUTED'}))
        self.assertFalse(self.al.needs_action({'verdict': 'UNVERIFIABLE'}))

    def test_a_fixed_without_a_reference_is_not_a_remediation(self):
        rx = self.al.REMEDIATION_RE
        self.assertIsNotNone(rx.match('OPEN'))
        self.assertIsNotNone(rx.match('CLIENT'))
        self.assertIsNotNone(rx.match('FIXED e880400'))
        self.assertIsNotNone(rx.match('PARTIAL WORKLOG.md:5950'))
        self.assertIsNone(rx.match('FIXED'))
        self.assertIsNone(rx.match('FIXED '))
        self.assertIsNone(rx.match('DONE'))


class DocConsistencyTests(SimpleTestCase):
    def setUp(self):
        self.dc = _load('doc_consistency')

    def test_a_correction_never_reaches_across_a_blank_line(self):
        lines = ['a', 'b stale claim', 'c', '', 'CORRECTED: something else',
                 'e']
        window = self.dc.correction_window(lines, 1, span=3)
        self.assertIn('b stale claim', window)
        self.assertNotIn('CORRECTED', window)
        window = self.dc.correction_window(lines, 4, span=3)
        self.assertIn('CORRECTED', window)
        self.assertNotIn('b stale claim', window)

    def test_status_of_falls_back_to_a_directory_row(self):
        # Synthetic keys on purpose, outside the docs tree: the docs gate's
        # dead-pointer check reads source files too, and a made-up markdown
        # path under the docs folder here would (rightly) fail it.
        by_path = {'estate/A.txt': {'status': 'GOVERNS'}}
        dirs = [('estate/history/', {'status': 'HISTORICAL'})]
        self.assertEqual(self.dc.status_of('estate/A.txt', by_path, dirs),
                         'GOVERNS')
        self.assertEqual(self.dc.status_of('estate/history/x.txt',
                                           by_path, dirs), 'HISTORICAL')
        self.assertIsNone(self.dc.status_of('estate/other.txt', by_path,
                                            dirs))


class PreshipSummaryTests(SimpleTestCase):
    """GATE-TRUTH-1: the final line derives what it re-proved from
    fix_proof's own summary, never from its own words."""

    def setUp(self):
        self.ps = _load('preship')

    def test_the_reproof_sentence_quotes_fix_proof(self):
        self.ps.FIX_PROOF_SCOPE = None
        self.assertIn('UNKNOWN', self.ps.reproof_sentence())
        self.ps.FIX_PROOF_SCOPE = ('== fix_proof: 3 check(s), 0 failed | '
                                   're-proven: 3 source file(s) ==')
        self.assertIn('3 source file(s) reverted individually',
                      self.ps.reproof_sentence())
        self.ps.FIX_PROOF_SCOPE = (
            '== fix_proof: 0 check(s), 0 failed | re-proven: 0 source '
            'file(s) - no behavioural source change under backend/ ==')
        line = self.ps.reproof_sentence()
        self.assertIn('NONE', line)
        self.assertIn('no behavioural source change under backend/', line)
        self.assertIn('Do not cite', line)
        self.ps.FIX_PROOF_SCOPE = 'garbage with no count'
        self.assertIn('UNKNOWN', self.ps.reproof_sentence())


class LedgerHeadTests(SimpleTestCase):
    """s107 follow-on 47 (AUD-E2E-009's residual, caught live): the two
    readers of the ledger's newest entry - the context pack every session
    starts from, and the state line every turn prints - must agree, and must
    pick the entry the HEADING says is newest. Ranking by date alone left a
    same-date tie to FILE ORDER, and section 6 is newest-FIRST, so the front
    page served follow-on 36 while HEAD was follow-on 46."""

    NEWEST_FIRST = (
        '## 6. Session log (append-only, newest first)\n\n'
        '### 2026-09-07 (session 107 follow-on 46) - the newest one\n\nbody\n\n'
        '### 2026-09-07 (session 107 follow-on 45) - an older one\n\nbody\n\n'
        '### 2026-09-07 (session 107 follow-on 36) - older still\n\nbody\n\n'
        '### 2026-09-06 (session 107) - yesterday\n\nbody\n')
    APPENDED_LAST = (
        '## 6. Session log (append-only, newest first)\n\n'
        '### 2026-09-07 (session 107 follow-on 36) - older still\n\nbody\n\n'
        '### 2026-09-07 (session 107 follow-on 45) - an older one\n\nbody\n\n'
        '### 2026-09-07 (session 107 follow-on 46) - the newest one\n\nbody\n')

    def setUp(self):
        self.cp = _load('context_pack')
        self.sl = _load('state_line')

    def _state_head(self, worklog):
        import re
        m = re.search(r'^## 6\. Session log.*?$', worklog, re.M)
        heads = re.findall(r'^### (.+)$', worklog[m.end():], re.M)
        dated = [(self.sl.heading_rank(h, i), h) for i, h in enumerate(heads)]
        return max(dated, key=lambda pair: pair[0])[1].strip()

    def test_both_readers_pick_the_newest_under_either_convention(self):
        for worklog in (self.NEWEST_FIRST, self.APPENDED_LAST):
            self.assertIn('follow-on 46',
                          self.cp.newest_entry(worklog).split('\n')[0])
            self.assertIn('follow-on 46', self._state_head(worklog))

    def test_a_base_session_entry_ranks_below_its_own_follow_ons(self):
        rank = self.cp.heading_rank
        self.assertLess(rank('2026-09-07 (session 107) - the base entry'),
                        rank('2026-09-07 (session 107 follow-on 1) - later'))
        self.assertLess(rank('2026-09-06 (session 107 follow-on 99) - older'),
                        rank('2026-09-07 (session 107) - a newer day'))
        self.assertLess(rank('2026-09-07 (session 106 follow-on 99) - older'),
                        rank('2026-09-07 (session 107) - a later session'))

    TOP_UP_LOG = (
        '## 6. Session log (append-only, newest first)\n\n'
        '### 2026-08-09 (session 71 top-up 6) - the newest one\n\nbody\n\n'
        '### 2026-08-09 (session 71 top-up 4) - an older one\n\nbody\n\n'
        '### 2026-08-09 (session 71 top-up) - the first top-up\n\nbody\n\n'
        '### 2026-08-09 (session 71) - the base entry\n\nbody\n')

    def test_the_older_top_up_spelling_ranks_like_follow_on(self):
        """s107 follow-on 48 (AUD-G1-018's neighbour, found while
        back-filling the missing top-up 5): session 71's eight entries say
        'top-up N', not 'follow-on N'. On 'follow-on' alone every one of
        them ranked -1 - a nine-way tie broken by file order, which is the
        exact failure heading_rank exists to remove. A bare 'top-up' is the
        first one (the ledger's own 71 sequence reads base, top-up,
        top-up 2), so it ranks above the base entry and below top-up 2."""
        for rank in (self.cp.heading_rank, self.sl.heading_rank):
            self.assertGreater(rank('2026-08-09 (session 71 top-up 6)'),
                               rank('2026-08-09 (session 71 top-up 4)'))
            self.assertLess(rank('2026-08-09 (session 71)'),
                            rank('2026-08-09 (session 71 top-up)'))
            self.assertLess(rank('2026-08-09 (session 71 top-up)'),
                            rank('2026-08-09 (session 71 top-up 2)'))
            # A top-up and a follow-on of the same number are the same
            # position: the ledger renamed the word, not the concept.
            self.assertEqual(rank('2026-09-01 (session 90 top-up 3)'),
                             rank('2026-09-01 (session 90 follow-on 3)'))

    def test_both_readers_pick_the_newest_top_up_entry(self):
        self.assertIn('top-up 6',
                      self.cp.newest_entry(self.TOP_UP_LOG).split('\n')[0])
        self.assertIn('top-up 6', self._state_head(self.TOP_UP_LOG))

    def test_the_two_readers_share_one_ranking(self):
        # Two standalone scripts by design; the ranking must not diverge.
        import inspect
        self.assertEqual(inspect.getsource(self.cp.heading_rank),
                         inspect.getsource(self.sl.heading_rank))

    def test_the_real_ledger_head_is_this_sessions_newest_entry(self):
        # The live file, not a fixture: whatever the newest entry is, both
        # readers must name the SAME one (the drift this closes was exactly
        # the two disagreeing with the file).
        import pathlib
        worklog = (pathlib.Path(__file__).resolve().parents[2]
                   / 'docs' / 'WORKLOG.md').read_text(encoding='utf-8',
                                                      errors='replace')
        entry = self.cp.newest_entry(worklog).split('\n')[0]
        self.assertTrue(entry.startswith('### 2026-'), entry)
        self.assertIn(entry[4:].strip(), self._state_head(worklog))


class TitledFixedWidthGateTests(SimpleTestCase):
    """AUD-E2E-007 (s107 follow-on 48). The dashboard's Needs-attention row
    painted a long policy number over the partner name: a fixed-width
    `flex: none` box does not clip, so the text simply overprints the next
    column. The s98 fix widened and clipped that one box; nothing stopped
    the next one, and looking for a gate found the SAME defect still live on
    the reason column beside it.

    The gate keys on the tell: a class rendered with a `title={...}`
    attribute is one whose author already knew the text could be cut off.
    That, plus a fixed px width and `flex: none`, with no overflow
    declaration, is the shape - and nothing else, which is why it is quiet
    enough to keep."""

    def setUp(self):
        self.audit = _load('audit')
        self.audit.CHECKS = []
        self.audit.WARNINGS = []

    def _run_over(self, tmp, css, tsx):
        """Run the checker against a synthetic frontend/src of our own, so
        the assertion is about the PREDICATE and not about today's repo."""
        import os as _os
        src = _os.path.join(tmp, 'frontend', 'src')
        _os.makedirs(src)
        with open(_os.path.join(src, 'probe.css'), 'w') as fh:
            fh.write(css)
        with open(_os.path.join(src, 'probe.tsx'), 'w') as fh:
            fh.write(tsx)
        self.audit.ROOT = tmp
        self.audit.CHECKS = []
        self.audit.category_titled_fixed_width_must_clip()
        return {name: ok for name, ok, _ in self.audit.CHECKS}

    TSX = ('export const P = () => (\n'
           '  <span className="probe-id" title={it.policy_no}>{it.policy_no}'
           '</span>\n);\n')
    BARE = '.probe-id {\n  width: 90px;\n  flex: none;\n}\n'
    CLIPPED = ('.probe-id {\n  width: 152px;\n  flex: none;\n'
               '  min-width: 0;\n  white-space: nowrap;\n'
               '  overflow: hidden;\n  text-overflow: ellipsis;\n}\n')

    def test_a_bare_fixed_width_titled_column_is_RED(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            results = self._run_over(tmp, self.BARE, self.TSX)
        clip = [ok for name, ok in results.items() if 'clips' in name]
        self.assertEqual(clip, [False], results)

    def test_the_same_column_clipped_is_GREEN(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            results = self._run_over(tmp, self.CLIPPED, self.TSX)
        clip = [ok for name, ok in results.items() if 'clips' in name]
        self.assertEqual(clip, [True], results)

    def test_a_comment_saying_overflow_does_not_count_as_the_guard(self):
        """Caught while red-proofing the gate itself: the rule it was
        written for explains itself in a comment that uses the word
        'overflow', and a substring test read that as the guard. A gate a
        COMMENT can disarm is not a gate."""
        import tempfile
        css = ('.probe-id {\n  /* no overflow guard here, on purpose */\n'
               '  width: 90px;\n  flex: none;\n}\n')
        with tempfile.TemporaryDirectory() as tmp:
            results = self._run_over(tmp, css, self.TSX)
        clip = [ok for name, ok in results.items() if 'clips' in name]
        self.assertEqual(clip, [False], results)

    def test_an_untitled_fixed_width_box_is_left_alone(self):
        """Dots, glyphs, swatches and spinners are fixed-width,
        flex:none and carry no text. Flagging them would be noise, and
        a noisy gate gets exempted - which is the failure these gates
        exist to stop. Measured on the real tree before the fix: 24
        fixed-width flex:none rules, of which the title tell selects
        exactly the two that carry text."""
        import tempfile
        css = self.CLIPPED + ('.probe-dot {\n  width: 8px;'
                              '\n  flex: none;\n}\n')
        tsx = self.TSX + ('export const D = () => '
                          '<span className=\"probe-dot\" />;\n')
        with tempfile.TemporaryDirectory() as tmp:
            results = self._run_over(tmp, css, tsx)
        names = [n for n in results if 'clips' in n]
        self.assertEqual([results[n] for n in names], [True], results)
        self.assertIn('1 guarded', ' '.join(names),
                      'the dot must not be counted as a guarded text '
                      'column - it is not a text column at all')

    def test_the_gate_is_registered_in_the_audit_run(self):
        import inspect
        source = inspect.getsource(self.audit.main)
        self.assertIn('category_titled_fixed_width_must_clip()', source,
                      'the check exists but nothing calls it')


class GateDrillCoverageTests(SimpleTestCase):
    """GATEDRILL-1 (s107 follow-on 49). Every preship gate is GREEN on a
    healthy tree by construction, so green says nothing about whether it is
    looking. The other half - watching it turn RED on a deliberate
    violation - was done for five gates in phase A and one in phase 0, and
    then four MORE gates were added over the next fortnight and nobody
    drilled any of them. `fix_proof` was among them: the gate that
    red-proves every other fix had never itself been red-proved.

    This is the part that stops it happening again. A gate declared in
    preship with no drill and no recorded prior drill fails here, at the
    turn the gate is added, rather than at the next audit."""

    def setUp(self):
        self.drill = _load('gate_drill')

    def test_every_preship_gate_has_a_drill(self):
        gates = self.drill.declared_gates()
        self.assertGreaterEqual(len(gates), 10, gates)
        missing = [g for g in gates
                   if g not in self.drill.DRILLS
                   and g not in self.drill.DRILLED_ELSEWHERE]
        self.assertEqual(
            missing, [],
            'these preship gates have never been shown to FAIL: %s. Add a '
            'drill to scripts/gate_drill.py DRILLS, or record where the '
            'red/green pair was pasted in DRILLED_ELSEWHERE. A gate nobody '
            'has seen fail is a claim, not a check.' % ', '.join(missing))

    def test_the_drill_list_names_no_gate_preship_does_not_declare(self):
        """The other direction: a drill for a gate that no longer exists is
        coverage that reads as real and tests nothing."""
        gates = set(self.drill.declared_gates())
        stray = sorted((set(self.drill.DRILLS)
                        | set(self.drill.DRILLED_ELSEWHERE)) - gates)
        self.assertEqual(stray, [],
                         'gate_drill names gates preship does not declare: '
                         '%s' % ', '.join(stray))

    def test_the_four_gates_added_after_the_audit_are_live_drills(self):
        """Recording a prior drill is fine for the six that had one. These
        four never did, so they must be DRILLS entries that actually run -
        not DRILLED_ELSEWHERE prose."""
        for gate in ('docs', 'alias_declared', 'fix_proof', 'frontend'):
            self.assertIn(gate, self.drill.DRILLS, gate)
            self.assertNotIn(gate, self.drill.DRILLED_ELSEWHERE, gate)

    def test_every_drill_restores_what_it_breaks(self):
        """The FM-17 rule, checked as a property of the source rather than
        trusted: a drill mutates one file, so it must restore inside a
        `finally` and assert the md5 afterwards. A drill that leaves its
        violation behind is worse than no drill."""
        import inspect
        for name, fn in sorted(self.drill.DRILLS.items()):
            src = inspect.getsource(fn)
            self.assertIn('finally:', src,
                          '%s must restore in a finally' % name)
            restores = ('md5(' in src or 'os.remove' in src)
            self.assertTrue(restores,
                            '%s must md5-check its restore, or delete the '
                            'file it created' % name)
            self.assertNotIn('git ', src,
                             '%s must not use git to build a test state '
                             '(FM-17)' % name)


class SendStateGrandfatherTests(SimpleTestCase):
    """AUD-G4-003: the send-state convention was FENCED, not APPLIED.

    The fence was real - the gate fails any NEW disagreement between a
    correspondence filename and its own header. What made it a fence rather
    than an applied convention was the seven files it waved through: named
    -DRAFT.md, each header plainly saying SENT, exempt since the day the gate
    was wired and reported a month later as a bare count nobody reads.

    They keep their names, and that is now a decision: measured over every
    tracked file, the seven are referenced 31 times across 14 files - 11 of
    those in docs/WORKLOG.md, which is APPEND-ONLY, and one in
    docs/CLIENT_ANSWER_INDEX.jsonl, which scripts/ask_check.py (mandatory
    before any client question) prints as a file:line citation of the
    client's own words. Renaming buys a tidier listing and costs edits to the
    record of what happened. What it may NOT be is invisible or open, and
    that is what these tests hold.
    """

    def setUp(self):
        self.audit = _load('audit')
        self.audit.CHECKS = []
        self.audit.WARNINGS = []

    def _run(self, root=None):
        """Run the send-state category and return {check name: ok} plus
        everything it printed."""
        import contextlib
        import io as _io
        if root is not None:
            self.audit.ROOT = root
        self.audit.CHECKS = []
        out = _io.StringIO()
        with contextlib.redirect_stdout(out):
            self.audit.category_send_state_signals()
        return ({name: ok for name, ok, _ in self.audit.CHECKS},
                out.getvalue())

    @staticmethod
    def _write(root, name, header):
        import os as _os
        d = _os.path.join(root, 'correspondence')
        if not _os.path.isdir(d):
            _os.makedirs(d)
        with open(_os.path.join(d, name), 'w') as fh:
            fh.write(header + '\n\nbody\n')

    def test_the_gate_NAMES_every_grandfathered_file_out_loud(self):
        """The residual itself. A count is a number nobody reads; a name is a
        file somebody can open, and it is the naming that turns a standing
        exemption back into something a reader can challenge."""
        _results, printed = self._run()
        for name in self.audit.SEND_STATE_KNOWN:
            self.assertIn(name, printed,
                          'the gate must NAME %s, not just count it' % name)

    def test_an_eighth_exemption_FAILS_instead_of_being_waved_through(self):
        """The one thing a known-bad baseline may never do is grow. Before
        this, adding a name to SEND_STATE_KNOWN was all it took to make a
        fresh contradiction green."""
        import tempfile
        newcomer = '2026-09-08-invented-DRAFT.md'
        with tempfile.TemporaryDirectory() as tmp:
            self._write(tmp, newcomer, '# probe\n\n**Status: SENT.**')
            self.audit.SEND_STATE_KNOWN = (
                self.audit.SEND_STATE_AT_WIRING + (newcomer,))
            results, _printed = self._run(tmp)
        shrink = [ok for name, ok in results.items() if 'shrink-only' in name]
        self.assertEqual(shrink, [False], results)
        # ...and it is the SHRINK-ONLY check that catches it, not the
        # disagreement check: the file itself is genuinely exempted, which
        # is exactly why the baseline needs a guard of its own.
        agree = [ok for name, ok in results.items()
                 if 'agree on send-state' in name]
        self.assertEqual(agree, [True], results)

    def test_a_stale_exemption_FAILS_rather_than_only_warning(self):
        """An exemption that no longer applies - the file renamed, stamped or
        gone - is a false statement sitting in the baseline. It used to raise
        a WARN, which preship does not fail on, so it could sit there
        indefinitely saying something untrue."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            self._write(tmp, 'keeper-SENT.md', '# probe\n\n**SENT.**')
            results, _printed = self._run(tmp)
        stale = [ok for name, ok in results.items() if 'stale' in name]
        self.assertEqual(stale, [False], results)

    def test_the_docstring_states_no_count_of_its_own(self):
        """The defect AUD-G4-003's refuter found INSIDE the gate: the
        docstring said 'the three grandfathered files' while the tuple held
        seven. It shipped in 4032ac4 and lived a month. A count in prose
        beside a tuple that carries the count is a second source with no
        way to keep it honest, so there is no count in the sentence now."""
        import re
        doc = self.audit.category_send_state_signals.__doc__
        found = re.search(r'(?:\bone|two|three|four|five|six|seven|eight|'
                          r'nine|ten|\d+)\s+grandfathered', doc, re.I)
        self.assertIsNone(
            found, 'the docstring hand-counts the baseline (%r) - the tuple '
            'is the count' % (found.group(0) if found else ''))


class AuditCitationTests(SimpleTestCase):
    """A file:line citation into a frozen audit artifact must still resolve.

    AUD-G4-003's refuter found the audit citing its OWN outbound record at
    line 78 - twice, as evidence - when line 78 is blank and the content is
    on 77. A citation that reads as evidence and points at nothing is worse
    than none: it is checkable-looking, so nobody checks it.

    Every assertion here runs over a synthetic register and a synthetic
    artifact, so it is about the PREDICATE and not about today's repo.
    """

    def setUp(self):
        self.audit = _load('audit')
        self.audit.CHECKS = []
        self.audit.WARNINGS = []

    # The synthetic artifact this class builds under a temp root. Its name
    # is held in pieces on purpose: a PROBE file under the audit folder is
    # something these tests CREATE and delete, not a pointer to reasoning
    # written down somewhere, and doc_consistency's paths check - correctly -
    # fails a source file that names a doc which does not exist. A bare name
    # with no '/' is not a path claim, which is the rule that check skips
    # on, so the joined form never appears as a literal here.
    AUDIT_DIR = 'docs/audit-2026-08'
    PROBE = 'PROBE.md'

    def _cite(self, spot):
        return '%s/%s:%s' % (self.AUDIT_DIR, self.PROBE, spot)

    def _run_over(self, tmp, records, artifact):
        import json
        import os as _os
        d = _os.path.join(tmp, 'docs', 'audit-2026-08')
        _os.makedirs(d)
        with open(_os.path.join(d, 'FINDINGS.jsonl'), 'w') as fh:
            fh.write('# a comment line the reader must skip\n')
            for rec in records:
                fh.write(json.dumps(rec, sort_keys=True) + '\n')
        with open(_os.path.join(d, self.PROBE), 'w') as fh:
            fh.write(artifact)
        self.audit.ROOT = tmp
        self.audit.CHECKS = []
        self.audit.WARNINGS = []
        self.audit.category_audit_citations_resolve()
        return {name: (ok, detail) for name, ok, detail in self.audit.CHECKS}

    # line 1 has text, line 2 is blank, line 3 has text.
    ARTIFACT = 'the real content\n\nsomething else\n'

    @staticmethod
    def _verdict(results):
        for name, (ok, detail) in results.items():
            if 'citations resolve' in name:
                return ok, detail
        raise AssertionError('the check did not run: %r' % (results,))

    def test_a_citation_that_lands_on_content_is_GREEN(self):
        import tempfile
        rec = {'id': 'AUD-X1-001',
               'evidence': self._cite(1) + ' says so'}
        with tempfile.TemporaryDirectory() as tmp:
            ok, _detail = self._verdict(
                self._run_over(tmp, [rec], self.ARTIFACT))
        self.assertTrue(ok)

    def test_a_citation_that_lands_on_a_BLANK_line_is_RED(self):
        """The observed defect, exactly: OUTBOUND_RECORD.md:78 is blank and
        the content is on 77."""
        import tempfile
        rec = {'id': 'AUD-X1-001',
               'evidence': self._cite(2) + ' says so'}
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = self._verdict(
                self._run_over(tmp, [rec], self.ARTIFACT))
        self.assertFalse(ok)
        self.assertIn('AUD-X1-001', detail)
        self.assertIn('BLANK', detail)

    def test_a_citation_past_the_end_of_the_file_is_RED(self):
        import tempfile
        rec = {'id': 'AUD-X1-001',
               'evidence': self._cite(900)}
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = self._verdict(
                self._run_over(tmp, [rec], self.ARTIFACT))
        self.assertFalse(ok)
        self.assertIn('past EOF', detail)

    def test_a_SPAN_is_read_as_a_span_and_one_line_of_content_carries_it(self):
        """A citation like :77-79 is a range. It resolves if ANY line in it
        carries content - demanding all of them would fail every quotation
        that spans a paragraph break."""
        import tempfile
        rec = {'id': 'AUD-X1-001',
               'evidence': self._cite('2-3')}
        with tempfile.TemporaryDirectory() as tmp:
            ok, _detail = self._verdict(
                self._run_over(tmp, [rec], self.ARTIFACT))
        self.assertTrue(ok)

    def test_a_SUPERSEDED_record_is_not_held_to_it(self):
        """The register is APPEND-ONLY: a shipped record with a bad citation
        cannot be edited, only replaced, and its successor carries the
        correction - which is exactly what happened to the real one
        (AUD-G4-003 -> AUD-G4-005). Failing on it would demand an edit the
        register forbids, and the gate would then be worked around."""
        import tempfile
        old = {'id': 'AUD-X1-001',
               'evidence': self._cite(2) + ' says so'}
        new = {'id': 'AUD-X1-002', 'supersedes': 'AUD-X1-001',
               'evidence': 'the line is 1, not 2: ' + self._cite(1)}
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = self._verdict(
                self._run_over(tmp, [old, new], self.ARTIFACT))
        self.assertTrue(ok, detail)

    def test_the_register_as_it_stands_today_has_no_broken_citation(self):
        """Not a substitute for the synthetic cases - it is the measurement
        that let this gate ship with no baseline and no exemption list."""
        ok, detail = self._verdict(self._live())
        self.assertTrue(ok, detail)

    def _live(self):
        self.audit.CHECKS = []
        self.audit.category_audit_citations_resolve()
        return {name: (ok, detail) for name, ok, detail in self.audit.CHECKS}


class QuantizeAllowlistTests(SimpleTestCase):
    """GRIDSHAPE-1 rode +1 onto grid_loader's bare-quantize allowance (the
    lattice-distance compare in lint_slab_signature). The register is the
    tripwire the audit gate counts against, so its contents are pinned
    here - loaded by path, so fix_proof's reverted worktree copy is the
    one under test: an allowance that appears or grows without this pin
    moving goes RED."""

    def test_the_quantize_allowlist_is_exactly_the_argued_set(self):
        audit = _load('audit')
        self.assertEqual(audit.QUANTIZE_ALLOWLIST, {
            'grid_loader.py': 4,       # rate-lossiness x3 + _near_2dp
            'ledger.py': 2,            # >2dp input refusal
            'unresolved_names.py': 1,  # Indian-grouping display
        })


class NoPendingMigrationsTests(SimpleTestCase):
    """Every model change ships WITH its migration (SIGNED-INVOICE-1 added
    DocumentKind.PARTNER_INVOICE + 0047; fix_proof required the migration
    itself to be machine-checked). `makemigrations --check` raises
    SystemExit when the models have drifted from the migration graph, so
    deleting a needed migration - or editing a model without one - turns
    this RED."""

    def test_models_match_the_migration_graph(self):
        from django.apps import apps
        from django.db.migrations.autodetector import MigrationAutodetector
        from django.db.migrations.loader import MigrationLoader
        from django.db.migrations.state import ProjectState
        loader = MigrationLoader(None, ignore_no_migrations=True)
        detector = MigrationAutodetector(
            loader.project_state(), ProjectState.from_apps(apps))
        changes = detector.changes(graph=loader.graph)
        self.assertNotIn(
            'core', changes,
            'core models have drifted from the migration graph - a model '
            'change is missing its migration: %r' % changes.get('core'))


class BehaviorGateParallelTests(SimpleTestCase):
    """GATE-TIME-1 (2026-10-06): the suite runs across worker processes
    because one process had grown to 81-104 s against a 90 s budget. What
    must stay true is pinned here on the gate's PURE helpers - the command
    it runs and the verdict it gives - so going parallel can never turn a
    red into a green, and going back to serial (the budget blown again) or
    losing the traceback helper goes RED in this file."""

    def setUp(self):
        self.bg = _load('behavior_gate')

    def test_the_gate_runs_the_suite_in_parallel(self):
        cmd = self.bg.suite_command()
        self.assertIn('--parallel', cmd)
        self.assertEqual(cmd[cmd.index('--parallel') + 1],
                         self.bg.PARALLEL_WORKERS)
        self.assertEqual(self.bg.PARALLEL_WORKERS, 'auto')
        # The whole suite, non-interactive: no label narrows it.
        self.assertEqual(cmd[2:6], ['test', '--noinput', '-v', '1'])
        self.assertEqual(len(cmd), 8)

    def test_serial_is_the_same_suite_in_one_process(self):
        serial = self.bg.suite_command(serial=True)
        self.assertNotIn('--parallel', serial)
        self.assertEqual(serial, self.bg.suite_command()[:6])

    def test_a_green_run_needs_tests_to_have_run(self):
        code, lines = self.bg.verdict(0, 'Ran 2701 tests in 17.2s\n\nOK\n')
        self.assertEqual(code, 0)
        self.assertIn('2701 tests passed', lines[0])
        code, lines = self.bg.verdict(0, 'Ran 0 tests in 0.0s\n\nOK\n')
        self.assertEqual(code, 2)
        self.assertIn('0 tests executed', lines[0])
        code, lines = self.bg.verdict(0, 'nothing ran at all\n')
        self.assertEqual(code, 2)
        self.assertIn('no "Ran N tests" line', lines[0])

    def test_a_failed_test_is_a_failure_and_shows_a_long_tail(self):
        body = '\n'.join('line %d' % i for i in range(200))
        out = body + '\nRan 15 tests in 0.5s\n\nFAILED (failures=1)\n'
        code, lines = self.bg.verdict(1, out)
        self.assertEqual(code, 1)
        self.assertIn('BEHAVIOR GATE FAILED (15 tests ran)', lines[0])
        # A red prints more than a green: with several workers the failing
        # traceback is not always inside the last few lines.
        self.assertGreater(self.bg.FAIL_TAIL_LINES, self.bg.TAIL_LINES)
        self.assertEqual(len(lines[1].splitlines()),
                         self.bg.FAIL_TAIL_LINES)

    def test_a_worker_failure_without_tblib_is_named_not_mistaken(self):
        # What Django prints when a test fails in a worker and tblib is
        # absent: the runner crashes, there is no "Ran" line. Still not a
        # green - and the message says what to install.
        out = ("test_x failed:\n    AssertionError('boom')\n"
               "Unfortunately, tracebacks cannot be pickled ... install "
               "tblib\nTypeError: cannot pickle 'traceback' object\n")
        code, lines = self.bg.verdict(1, out)
        self.assertEqual(code, 2)
        self.assertIn('tblib is missing', lines[0])
        self.assertIn('requirements-dev.txt', lines[0])
        self.assertIn('--serial', lines[0])
        # The same words on a GREEN run change nothing.
        self.assertEqual(self.bg.verdict(
            0, 'tblib\nRan 3 tests in 0.1s\n\nOK\n')[0], 0)

    def test_without_tblib_it_runs_in_one_process_and_says_so(self):
        # A venv with the runtime pins only (CI until 2026-12-15). There the gate must behave
        # exactly as it did before: the same suite, one process - never a
        # refusal, never a skipped test - with a line saying why it was
        # slow and what to install.
        serial, note = self.bg.run_mode(serial_asked=False, tblib_ok=False)
        self.assertTrue(serial)
        self.assertIn('tblib is not installed', note)
        self.assertIn('requirements-dev.txt', note)
        self.assertIn('Slower, not weaker', note)
        # With it: parallel, nothing to say.
        self.assertEqual(self.bg.run_mode(False, True), (False, None))
        # Asked for: one process, nothing to explain.
        self.assertEqual(self.bg.run_mode(True, False), (True, None))
        self.assertEqual(self.bg.run_mode(True, True), (True, None))

    def test_the_budget_was_not_raised_to_make_room(self):
        self.assertEqual(_load('preship').BEHAVIOR_TIMEOUT, 90)


class WorktreeGatesTests(SimpleTestCase):
    """WORKTREE-GATES-1 (2026-10-26). Claude Code puts a session's git
    worktree INSIDE the main checkout (`.claude/worktrees/<name>/`). From
    the main checkout, preship's walk and the docs gate's walk went down
    into it and judged its files as the main checkout's own - every
    turn-end hook failed on the worktree's untouched PROPOSAL.md and on its
    ledger's history paths. From the worktree, the behaviour gate and the
    red proof found no venv (it is gitignored) and reported HARNESS SICK.
    Both layouts are built here in a temp directory, no database. (The
    docs gate's one git call, check-ignore, finds no repository there and
    so excuses nothing - a dead pointer stays a failure.)

    The pointers are assembled, never written out whole: the docs gate
    reads this source file too, and a made-up path spelt here would
    (rightly) fail it."""

    OWN_REF = 'docs/' + 'GONE_OWN.md'
    NESTED_REF = 'docs/' + 'GONE_NESTED.md'

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        main = Path(self._tmp.name) / 'main'
        wt = main / '.claude' / 'worktrees' / 'wt1'
        admin = main / '.git' / 'worktrees' / 'wt1'
        admin.mkdir(parents=True)
        (admin / 'commondir').write_bytes(b'../..\n')
        wt.mkdir(parents=True)
        (wt / '.git').write_bytes(
            ('gitdir: %s\n' % admin.as_posix()).encode('ascii'))
        (main / 'docs').mkdir()
        (main / 'docs' / 'a.md').write_bytes(
            ('Our own pointer: see %s\n' % self.OWN_REF).encode('ascii'))
        (wt / 'docs').mkdir()
        (wt / 'docs' / 'WORKLOG.md').write_bytes(
            ('History of the other checkout: see %s\n'
             % self.NESTED_REF).encode('ascii'))
        (wt / 'PROPOSAL.md').write_bytes('non-ASCII \u20b9\n'.encode('utf-8'))
        clone = main / 'vendored_clone'
        (clone / '.git').mkdir(parents=True)
        (clone / 'x.md').write_bytes(b'nested clone\n')
        self.main, self.wt = main, wt
        self.main_venv = main / '.venv' / 'Scripts' / 'python.exe'

    def _make_main_venv(self):
        self.main_venv.parent.mkdir(parents=True)
        self.main_venv.write_bytes(b'')

    def test_a_linked_worktree_knows_its_main_checkout(self):
        cp = _load('checkout_paths')
        self.assertTrue(cp.is_other_checkout(str(self.wt)))
        self.assertTrue(cp.is_other_checkout(str(self.main / 'vendored_clone')))
        self.assertFalse(cp.is_other_checkout(str(self.main / 'docs')))
        self.assertEqual(os.path.normcase(cp.main_checkout(str(self.wt))),
                         os.path.normcase(str(self.main)))
        self.assertIsNone(cp.main_checkout(str(self.main)))   # .git is a dir
        # A submodule's .git file points at a directory with no commondir.
        sub = self.main / 'sub'
        (sub / 'modgit').mkdir(parents=True)
        (sub / '.git').write_bytes(
            ('gitdir: %s\n' % (sub / 'modgit').as_posix()).encode('ascii'))
        self.assertIsNone(cp.main_checkout(str(sub)))

    def test_no_venv_anywhere_is_still_the_worktrees_own_missing_path(self):
        cp = _load('checkout_paths')
        self.assertEqual(cp.venv_python(str(self.wt)),
                         os.path.join(str(self.wt), '.venv', 'Scripts',
                                      'python.exe'))
        self._make_main_venv()
        self.assertEqual(os.path.normcase(cp.venv_python(str(self.wt))),
                         os.path.normcase(str(self.main_venv)))
        own = self.wt / '.venv' / 'bin' / 'python'
        own.parent.mkdir(parents=True)
        own.write_bytes(b'')
        self.assertEqual(cp.venv_python(str(self.wt)), str(own),
                         "a worktree's own venv wins over the main one")

    def test_the_behaviour_gate_finds_the_main_venv_from_a_worktree(self):
        self._make_main_venv()
        bg = _load('behavior_gate')
        bg.ROOT = str(self.wt)
        self.assertEqual(os.path.normcase(bg._venv_python()),
                         os.path.normcase(str(self.main_venv)))

    def test_the_red_proof_finds_it_too_and_watches_the_lookup(self):
        self._make_main_venv()
        fp = _load('fix_proof')
        fp.ROOT = str(self.wt)
        self.assertEqual(os.path.normcase(fp.venv_python()),
                         os.path.normcase(str(self.main_venv)))
        self.assertIn('scripts/checkout_paths.py', fp.WATCHED_HARNESS)

    def test_preship_does_not_judge_another_checkouts_files(self):
        ps = _load('preship')
        ps.ROOT = str(self.main)
        rels = sorted(rel for rel, _full in ps.authored_files())
        self.assertIn('docs/' + 'a.md', rels)
        self.assertEqual([r for r in rels if r.startswith('.claude/')], [],
                         rels)
        self.assertEqual([r for r in rels if r.startswith('vendored_clone')],
                         [], rels)

    def test_the_docs_gate_does_not_judge_another_checkouts_pointers(self):
        dc = _load('doc_consistency')
        rep = dc.Report()
        dc.check_paths(str(self.main), [], rep)
        self.assertEqual(len(rep.fails), 1, rep.lines)
        detail = rep.fails[0][1]
        # The main checkout's own dead pointer is still caught...
        self.assertIn(self.OWN_REF, detail)
        # ...and the nested worktree's history is its own gate's business.
        self.assertNotIn(self.NESTED_REF, detail)
