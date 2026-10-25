#!/usr/bin/env python
"""doc_consistency.py - DOC-TRUTH-1. The documentation estate, checked.

WHY THIS EXISTS. Tanish, 2026-08-29: "too many scattered and stale docs..
its super fatal.. cause u cannot keep track of stuff and make mistakes."

He is describing a measured thing, not a feeling. Measured 2026-08-29:
172 markdown files, 3.2 MB, 42,951 lines. Of the 71 docs under docs/ and
the repo root, 39 are records of finished work and 13 are documents you
must obey - and NOTHING distinguished them mechanically. Status lived in
freeform prose ("STATUS: DONE session 65", "HISTORICAL now", "STATUS:
LIVE"), which means:

  - a session cannot tell a live doc from a dead one without reading it;
  - `docs/SPRINT_QUEUE_2026-08-08.md` still announces "STATUS: LIVE" and
    also says it was superseded - inside one file;
  - a purpose-built scanner written the same day mis-flagged
    `docs/WORKLOG.md` - the LIVE ledger - as HISTORICAL, because the word
    appears in its own header prose. If a scanner gets it wrong, a tired
    human at the end of a session certainly can.

And the cost is not tidiness. On 2026-08-28 a LIVE backlog item still told
a future session that motor was blocked on the client; it had been answered
seven weeks earlier. Acting on it would have re-asked the client a settled
question - the exact failure `scripts/ask_check.py` exists to prevent, one
layer up. Four corrections made that day had to be corrected again.

WHAT IT CHECKS (each one a defect this repo actually shipped):

  1. COVERAGE. Every .md under docs/ and the repo root is declared in
     docs/DOC_REGISTRY.jsonl, and every declared path exists. A doc nobody
     classified is how a dead plan keeps looking alive.
  2. STATUS. From a closed vocabulary, and a HISTORICAL doc must say what
     closed it. "Historical" with no reason is an assertion, not a record.
  3. UNCLASSIFIED RATCHET. Undecided docs are allowed - pretending they do
     not exist is not - but the count may only ever SHRINK, exactly like
     the ASCII baseline. Same rule, same reason.
  4. CROSS-REFERENCES. Every D-nn cited by a GOVERNS or REFERENCE doc
     resolves to a row in docs/DECISIONS.md. HISTORICAL docs are exempt:
     they legitimately cite the pre-DECISIONS.md numbering (D-1..D-5),
     which is a DIFFERENT scheme from D-01..D-49 and must not be conflated.
  5. SUPERSESSION. A retired number may appear in a live doc only inside a
     marked correction ("CORRECTED", "superseded", "used to say", "was").
     A bare restatement of a dead figure is the failure this whole file is
     about.

WHAT IT DELIBERATELY DOES NOT DO. It does not read doc bodies into anyone's
context, does not rewrite prose, and does not delete anything. Pruning is a
human act; this only makes the estate legible enough to prune safely.

Exit codes: 0 = pass (warnings allowed), 1 = a check failed,
2 = the checker itself could not run (registry missing/unparseable) -
never confused with "the docs are fine".

Usage:
    python scripts/doc_consistency.py            # check this tree
    python scripts/doc_consistency.py --root DIR # check another checkout
    python scripts/doc_consistency.py --summary  # counts only
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(HERE)

# WORKTREE-GATES-1: a walk stops at a directory that is another checkout
# (Claude Code's `.claude/worktrees/<name>/`): its docs and its ledger are
# that checkout's estate, judged by its own gate - see checkout_paths.py.
sys.path.insert(0, HERE)
import checkout_paths  # noqa: E402

REGISTRY = os.path.join('docs', 'DOC_REGISTRY.jsonl')
DECISIONS = os.path.join('docs', 'DECISIONS.md')

# Real top-level directories. A 'path' whose first segment is not one
# of these is prose that happens to contain a slash, not a pointer.
# client_data/ is DELIBERATELY absent: it is gitignored real client
# data, present on one machine and not the next, and tracked reports
# point into it on purpose for the names they must not carry (the
# s68 convention). Checking those would fail on every other checkout.
TOP_DIRS = {'docs', 'scripts', 'backend', 'frontend',
            'correspondence'}

STATUSES = ('GOVERNS', 'REFERENCE', 'HISTORICAL', 'UNCLASSIFIED')
LIVE = ('GOVERNS', 'REFERENCE')

SKIP_DIRS = {'.git', 'node_modules', '.venv', 'venv', 'staticfiles', 'dist',
             'build', '__pycache__', 'archive', 'design-reference',
             'correspondence', 'client_data', 'frontend',
             'Online data Workings'}

# UNCLASSIFIED RATCHET. Shrink-only, same contract as scripts/ascii_baseline
# .json: this is a CEILING that records reality, never a target and never a
# licence. Raise it only in the same commit as a deliberate, explained
# addition; lowering it is the normal direction.
#   2026-08-29 (s106): 2 - SPRINT_QUEUE_2026-08-08 (its own header says
#   both LIVE and superseded) and SPRINT_E2E_PLAN (says "STATUS: PLAN"
#   while phases 1 and 5 have scripts that exist and run). Both need a
#   human call, not a guess by me.
#   2026-08-29 (s106 follow-on 6): 0 - and NOT by a guess. Both were
#   settled by evidence rather than by preference: the ledger closes the
#   E2E plan outright ("phases 1-7 are now all done", s98), and the queue
#   doc sequenced a deadline that has passed. Its deferred pile was swept
#   item by item first, which recovered LIFE-PPT-1 - an answered client
#   question whose ONLY home was that file. Retiring a doc without
#   reading what it uniquely holds is how an answer gets lost, so the
#   sweep is the precedent, not the classification.
UNCLASSIFIED_CEILING = 0

# A retired value may not be restated as fact in a live doc. Keep these
# DISTINCTIVE - a bare "189" would fire on prose about anything. Each entry
# names what replaced it so the failure message can teach.
RETIRED_CLAIMS = (
    {'value': '1,81,572.27',
     'meaning': 'the July cycle net payable total',
     'replaced_by': '1,86,904.58',
     'since': '2026-08-27 (s104, GRID-1 + PARITY-1)'},
    {'value': '186 / 58',
     'meaning': 'the July records / priced counts',
     'replaced_by': '189 / 62',
     'since': '2026-08-27 (s104)'},
    {'value': "preship's seven gates",
     'meaning': 'the preship gate count',
     'replaced_by': 'NINE gates (alias_declared and docs were added)',
     'since': '2026-08-28 (s106)'},
    # Written by me earlier the SAME DAY, and out of date before the day
    # ended - the docs gate made it nine. Registered rather than quietly
    # corrected: a number that moved twice in one session is exactly what a
    # register is for.
    {'value': 'EIGHT since s106',
     'meaning': 'the preship gate count, my own first correction of it',
     'replaced_by': 'NINE since s106',
     'since': '2026-08-29 (s106, the docs gate)'},
    {'value': '1 of 6 gate-1 probes is written',
     'meaning': 'how much of the trust-and-fix sprint was evidenced',
     'replaced_by': 'three probes written; items 3g and 3b done',
     'since': '2026-08-28 (s106)'},
    {'value': '101 of its 116 records can price',
     'meaning': 'how many motor records could price with no client input',
     'replaced_by': 'NO motor policy can price today (D-03)',
     'since': '2026-08-28 (s105, corrected the same day)'},
    # The two below were left in docs/SPRINT_UNBLOCKED_QUEUE.md ON PURPOSE
    # by the s105 handoff, as this checker's first real test cases: "hand-
    # fixing is what failed four times today, and a checker that catches
    # them mechanically is worth more than me patching them again". Both
    # entries were added BEFORE the prose was touched, and the checker was
    # run to confirm it goes RED and names the file and line - a check
    # written after the fix proves nothing about whether it would fire.
    # Note how NARROW the first value is. A bare "three gates" would fire
    # on docs/SPRINT_TRUST_AND_FIX_PLAN.md, whose prove/fix/prove triad is
    # current and correct, and on the WORKLOG entries about it - a check
    # that cries wolf gets switched off.
    {'value': 'The three gates, all ours',
     'meaning': "the count of OUR OWN gates still holding motor",
     'replaced_by': 'FIVE gates (D-03, corrected twice on 2026-08-28)',
     'since': '2026-08-28 (s105, after an independent re-check)'},
    # The gate count has now moved three times in two days (seven -> eight
    # -> nine -> ten). That is not churn to be embarrassed about; it is
    # exactly what a register is for, and each move is one line here.
    {'value': 'NINE since s106',
     'meaning': 'the preship gate count',
     'replaced_by': ('TEN (the frontend gate landed with CI-1/FEGATE-1; it '
                     'emits three check lines, so a run now prints 12 '
                     'checks across 10 gates)'),
     'since': '2026-08-29 (s106, CI-1 + FEGATE-1)'},
    {'value': 'NINE gates: ascii',
     'meaning': 'the preship gate list in CODEBASE_MAP',
     'replaced_by': 'TEN gates - frontend was added',
     'since': '2026-08-29 (s106, CI-1 + FEGATE-1)'},
    {'value': 'grid answer + matrix load',
     'meaning': ('motor release framed as still waiting on a client grid '
                 'answer'),
     'replaced_by': ('matrix load + activate + frozen-region edit - ALL '
                     'ours; the OD/TP matrix was answered 2026-07-06 and '
                     're-stated at the s24 sign-off, so asking again is a '
                     're-ask (D-03)'),
     'since': '2026-08-28 (s105)'},
)

# Words that make an appearance a CORRECTION rather than an assertion.
CORRECTION = re.compile(
    r'(correct(ed|ion)|supersed|used to|no longer|was wrong|WRONG|'
    r'previously|stale|retired|replaced|instead of|not\s+true|refut)', re.I)

# A doc path NAMED in prose or a code comment. Only refs containing a
# '/' are checked - a bare 'X.md' in a sentence is not a path claim.
DOC_PATH = re.compile(r'[A-Za-z0-9_./-]+[.]md\b')
D_REF = re.compile(r'\bD-(\d{1,3})\b')
D_ROW = re.compile(r'^\|\s*(D-\d{1,3})\s*\|', re.M)


class Report(object):
    def __init__(self):
        self.fails = []
        self.warns = []
        self.lines = []

    def fail(self, check, detail):
        self.fails.append((check, detail))
        self.lines.append('  FAIL  [%s] %s' % (check, detail))

    def warn(self, check, detail):
        self.warns.append((check, detail))
        self.lines.append('  warn  [%s] %s' % (check, detail))

    def ok(self, check, detail):
        self.lines.append('  PASS  [%s] %s' % (check, detail))


def read(root, rel):
    path = os.path.join(root, rel)
    if not os.path.exists(path):
        return None
    return io.open(path, encoding='utf-8', errors='replace').read()


def load_registry(root, override=''):
    if override:
        if not os.path.exists(override):
            return None, 'registry %s does not exist' % override
        text = io.open(override, encoding='utf-8', errors='replace').read()
    else:
        text = read(root, REGISTRY)
    if text is None:
        return None, 'docs/DOC_REGISTRY.jsonl is missing'
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        try:
            rows.append(json.loads(line))
        except ValueError as exc:
            return None, 'docs/DOC_REGISTRY.jsonl line %d is not JSON: %s' \
                         % (n, exc)
    return rows, ''


def walk_dirs(dirpath, dirnames):
    """The subdirectories a walk enters: not a skipped basename, and not
    another checkout (WORKTREE-GATES-1)."""
    return [d for d in dirnames if d not in SKIP_DIRS
            and not checkout_paths.is_other_checkout(
                os.path.join(dirpath, d))]


def markdown_files(root):
    out = set()
    docs = os.path.join(root, 'docs')
    if os.path.isdir(docs):
        for dp, dns, fns in os.walk(docs):
            dns[:] = walk_dirs(dp, dns)
            for fn in fns:
                if fn.lower().endswith('.md'):
                    full = os.path.join(dp, fn)
                    out.add(os.path.relpath(full, root).replace('\\', '/'))
    for fn in os.listdir(root):
        if fn.lower().endswith('.md') and os.path.isfile(
                os.path.join(root, fn)):
            out.add(fn)
    return out


def status_of(rel, by_path, dirs):
    if rel in by_path:
        return by_path[rel]['status']
    for prefix, row in dirs:
        if rel.startswith(prefix):
            return row['status']
    return None


def check_coverage(root, rows, rep):
    by_path = {r['path']: r for r in rows if not r['path'].endswith('/')}
    dirs = [(r['path'], r) for r in rows if r['path'].endswith('/')]
    real = markdown_files(root)

    uncovered = sorted(r for r in real
                       if status_of(r, by_path, dirs) is None)
    if uncovered:
        rep.fail('coverage',
                 '%d doc(s) exist but are NOT declared in %s. An undeclared '
                 'doc is how a finished plan keeps looking live - classify '
                 'each (GOVERNS / REFERENCE / HISTORICAL / UNCLASSIFIED):\n'
                 % (len(uncovered), REGISTRY)
                 + '\n'.join('        ' + u for u in uncovered))
    else:
        rep.ok('coverage', '%d doc(s), all declared' % len(real))

    ghosts = sorted(p for p in by_path
                    if not os.path.exists(os.path.join(root, p)))
    if ghosts:
        rep.fail('coverage',
                 '%d registry entr(y/ies) name a file that does not exist. '
                 'Either the doc moved and the registry was not updated, or '
                 'it was deleted without a record:\n' % len(ghosts)
                 + '\n'.join('        ' + g for g in ghosts))
    return by_path, dirs, real


def check_status(rows, rep):
    bad = [r for r in rows if r.get('status') not in STATUSES]
    if bad:
        rep.fail('status',
                 'status must be one of %s:\n' % ', '.join(STATUSES)
                 + '\n'.join('        %s -> %r' % (r.get('path'),
                                                   r.get('status'))
                             for r in bad))
    unclosed = [r for r in rows
                if r.get('status') == 'HISTORICAL'
                and not (r.get('closed_by') or '').strip()]
    if unclosed:
        rep.fail('status',
                 '%d HISTORICAL entr(y/ies) do not say WHAT closed them. '
                 '"Historical" without a reason is an assertion, not a '
                 'record:\n' % len(unclosed)
                 + '\n'.join('        ' + r['path'] for r in unclosed))
    if not bad and not unclosed:
        rep.ok('status', 'every entry carries a legal status, and every '
                         'HISTORICAL one says what closed it')

    n = sum(1 for r in rows if r.get('status') == 'UNCLASSIFIED')
    if n > UNCLASSIFIED_CEILING:
        rep.fail('ratchet',
                 'UNCLASSIFIED docs: %d, ceiling %d. The ceiling is '
                 'shrink-only. Classify one (or raise the ceiling in the '
                 'SAME commit, with the reason) - do not leave the estate '
                 'less legible than you found it.' % (n, UNCLASSIFIED_CEILING))
    elif n < UNCLASSIFIED_CEILING:
        rep.warn('ratchet',
                 'UNCLASSIFIED is down to %d (ceiling %d) - lower '
                 'UNCLASSIFIED_CEILING to %d in this commit to lock the '
                 'gain in.' % (n, UNCLASSIFIED_CEILING, n))
    else:
        rep.ok('ratchet', 'UNCLASSIFIED docs: %d (at the ceiling)' % n)


def check_cross_refs(root, by_path, dirs, real, rep):
    dec = read(root, DECISIONS)
    if dec is None:
        rep.fail('xref', 'docs/DECISIONS.md is missing - D-nn references '
                         'cannot be resolved against anything')
        return
    defined = set(D_ROW.findall(dec))
    if not defined:
        rep.fail('xref', 'docs/DECISIONS.md yielded ZERO D-nn table rows. '
                         'Either the table format changed or the file is '
                         'empty; refusing to report every reference as '
                         'dangling on the strength of a parse that clearly '
                         'did not work.')
        return
    dangling = {}
    for rel in sorted(real):
        if status_of(rel, by_path, dirs) not in LIVE:
            continue
        text = read(root, rel) or ''
        for num in set(D_REF.findall(text)):
            ref = 'D-%s' % num
            padded = 'D-%02d' % int(num)
            if ref in defined or padded in defined:
                continue
            dangling.setdefault(ref, []).append(rel)
    if dangling:
        rep.fail('xref',
                 '%d D-nn reference(s) in LIVE docs resolve to no row in '
                 'docs/DECISIONS.md. Note D-1..D-5 are the PRE-register '
                 'numbering and mean different things from D-01..D-05 - '
                 'never conflate them:\n' % len(dangling)
                 + '\n'.join('        %-6s cited by %s'
                             % (k, ', '.join(sorted(set(v))[:4]))
                             for k, v in sorted(dangling.items())))
    else:
        rep.ok('xref', 'every D-nn cited by a GOVERNS/REFERENCE doc resolves')


def live_lines(rel, text, by_path):
    """The lines of `rel` that ASSERT something now.

    A doc may declare `history_from` in the registry: a heading after which
    its content is an append-only RECORD, not a claim. docs/WORKLOG.md is
    the case that forced this - its own header says sections 0-5 are updated
    in place while section 6 is an append-only session log, and an entry
    reading "End state 186 / 58 / Rs 1,81,572.27" was TRUE the day it was
    written. Rewriting it would destroy the audit trail and break the
    ledger's own append-only rule.

    This is a boundary, not an exemption, and the distinction matters: the
    LIVE half stays fully checked - and the live half is where the damage
    came from. The 2026-08-28 incident was a BACKLOG item (section 5)
    telling a future session that motor was blocked on the client. That
    line is still inside the checked region.
    """
    lines = text.splitlines()
    marker = (by_path.get(rel) or {}).get('history_from')
    if not marker:
        return list(enumerate(lines, 1))
    for i, line in enumerate(lines):
        if line.strip().startswith(marker):
            return list(enumerate(lines[:i], 1))
    # The marker is declared but absent: the doc was restructured and the
    # registry was not updated. Check the WHOLE file rather than silently
    # trusting a boundary that is no longer there.
    return list(enumerate(lines, 1))


# CLAUDE.md is injected into EVERY session, so its length is a tax on
# every turn of every sprint - and FM-1's countermeasure has said "CLAUDE.md
# under 200 lines" since the file was written. It was 263 on 2026-08-29,
# breaking its own stated rule for weeks with nothing to notice. A rule
# about adherence that depends on adherence is not a rule.
#
# SHRINK-ONLY, same contract as UNCLASSIFIED_CEILING and ascii_baseline:
# this ceiling records reality and may be lowered, never raised to make a
# red run green. Adding a rule means removing a story - the incidents live
# in docs/FAILURE_MODES.md section 4.
CONTEXT_FILE = 'CLAUDE.md'
CONTEXT_FILE_CEILING = 200


def check_context_file_size(root, rep):
    path = os.path.join(root, CONTEXT_FILE)
    if not os.path.isfile(path):
        rep.fail('size', '%s does not exist - it is the file injected into '
                         'every session.' % CONTEXT_FILE)
        return
    with io.open(path, encoding='utf-8', errors='replace') as fh:
        n = len(fh.read().splitlines())
    if n > CONTEXT_FILE_CEILING:
        rep.fail('size',
                 '%s is %d lines, over its %d-line ceiling by %d. It is '
                 'injected into EVERY session, so every line taxes every '
                 'turn. Move the NARRATIVE out (incidents belong in '
                 'docs/FAILURE_MODES.md section 4, history in the WORKLOG) '
                 'and keep the RULE. Do NOT raise the ceiling.'
                 % (CONTEXT_FILE, n, CONTEXT_FILE_CEILING,
                    n - CONTEXT_FILE_CEILING))
    else:
        rep.ok('size', '%s is %d lines (ceiling %d)'
               % (CONTEXT_FILE, n, CONTEXT_FILE_CEILING))


def correction_window(lines, i, span=3):
    """The lines a correction marker may speak for: at most `span` either
    side of line i, and NEVER across a blank line.

    THE BLANK-LINE STOP WAS ADDED 2026-08-29, after this checker was run
    against the two stale spots the s105 handoff deliberately left in
    docs/SPRINT_UNBLOCKED_QUEUE.md as its first test cases. It caught one
    and MISSED the other, and the reason is the whole point: a bare
    plus/minus-3 window let a "**CORRECTED the same day...**" paragraph at
    line 213 - which corrects an entirely DIFFERENT claim ("101 could
    price") - vouch for a stale "grid answer" parenthetical at line 211.
    PROXIMITY IS NOT ABOUTNESS. A correction explains its own paragraph
    and may not shield its neighbour, so a blank line ends its reach.

    This was a false NEGATIVE, the expensive kind - it reports green while
    the stale text sits there being read. It was found only by running the
    checker against a known-bad file instead of trusting that it worked,
    which is the same rule scripts/fix_proof.py enforces on code.
    """
    lo = i
    while lo > max(0, i - span) and lines[lo - 1].strip():
        lo -= 1
    hi = i
    while hi < min(len(lines) - 1, i + span) and lines[hi + 1].strip():
        hi += 1
    return chr(10).join(lines[lo:hi + 1])


def check_supersession(root, by_path, dirs, real, rep):
    hits = []
    unmarked = []
    for rel in sorted(real):
        if status_of(rel, by_path, dirs) not in LIVE:
            continue
        text = read(root, rel)
        if text is None:
            continue
        marker = (by_path.get(rel) or {}).get('history_from')
        if marker and marker not in text:
            unmarked.append((rel, marker))
        numbered = live_lines(rel, text, by_path)
        lines = [ln for _n, ln in numbered]
        offset = {i: n for i, (n, _ln) in enumerate(numbered)}
        for claim in RETIRED_CLAIMS:
            for i, line in enumerate(lines):
                if claim['value'] not in line:
                    continue
                if CORRECTION.search(correction_window(lines, i)):
                    continue
                hits.append((rel, offset.get(i, i + 1), claim,
                             line.strip()[:88]))
    if unmarked:
        rep.fail('supersession',
                 '%d doc(s) declare a history_from heading that is no longer '
                 'in the file - the doc was restructured and the registry '
                 'was not. The whole file was checked instead of trusting a '
                 'boundary that has moved:\n' % len(unmarked)
                 + '\n'.join('        %s declares %r' % (r, m)
                             for r, m in unmarked))
    if hits:
        rep.fail('supersession',
                 '%d retired value(s) restated as fact in a LIVE doc. A '
                 'superseded number may appear ONLY inside a marked '
                 'correction:\n' % len(hits)
                 + '\n'.join(
                     '        %s:%d  %r (%s) was replaced by %s on %s\n'
                     '            %s'
                     % (rel, ln, c['value'], c['meaning'], c['replaced_by'],
                        c['since'], txt)
                     for rel, ln, c, txt in hits))
    else:
        rep.ok('supersession',
               '%d retired value(s) tracked, none restated as fact in a '
               'live doc' % len(RETIRED_CLAIMS))


def check_paths(root, registry, rep):
    """Every doc path NAMED anywhere must exist.

    WHY IT IS HERE. Measured 2026-08-29: 51 source files carry 59 provenance
    references to a doc by path ("see docs/SPRINT_RUN_SITE_PLAN.md"), and 7
    live docs carry 62 more. Those pointers are how a reader gets from code
    to the reasoning behind it. Nothing checked them, so moving or renaming
    a doc silently turned them into dead ends - and a dead pointer is worse
    than none, because it looks like an answer exists.

    This is also what makes REORGANISING the estate safe: with this check
    running, a doc cannot be moved without every reference to it being
    updated in the same commit.
    """
    dangling = {}
    scanned = 0
    by_path = {r['path']: r for r in registry if not r['path'].endswith('/')}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in walk_dirs(dp, dns) if d != 'migrations']
        for fn in fns:
            if not fn.endswith(('.md', '.py', '.ps1')):
                continue
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, root).replace('\\', '/')
            try:
                text = io.open(full, encoding='utf-8',
                               errors='replace').read()
            except OSError:
                continue
            scanned += 1
            # A .md file's append-only history region records paths that
            # were correct WHEN WRITTEN. Renaming a draft to -SENT does not
            # make yesterday's entry false, and rewriting it would break the
            # ledger's append-only rule. Only the LIVE region asserts.
            if rel.endswith('.md'):
                text = '\n'.join(ln for _n, ln in
                                  live_lines(rel, text, by_path))
            for ref in set(DOC_PATH.findall(text)):
                ref = ref.strip('.,;:)`"\'')
                if '/' not in ref or ref.startswith(('http', 'www.')):
                    continue
                # Elisions and placeholders are not path claims: '...' in
                # prose, and template names a command prints for the user
                # to fill in.
                if ('...' in ref or 'YYYY' in ref or '<' in ref
                        or '>' in ref or '*' in ref):
                    continue
                if os.path.exists(os.path.join(root, ref)):
                    continue
                # ...and it may be relative to the file that names it.
                if os.path.exists(os.path.join(os.path.dirname(full), ref)):
                    continue
                if not ref.split('/')[0] in TOP_DIRS:
                    continue
                dangling.setdefault(ref, set()).add(rel)
    # A reference can dangle for two very different reasons, and only one
    # is a defect. A path .gitignore ITSELF declares local-only (the
    # hosted-accounts handout with its credentials, client_data/ books) is
    # DELIBERATELY absent from every fresh clone - the pointer is not dead,
    # it points outside the repo, and rewriting the historical docs that
    # name it would break the append-only rule. git check-ignore answers by
    # RULE, not by presence, so this partition is identical on the machine
    # that has the file and on the CI runner that does not.
    #
    # FOUND THE HARD WAY (s107): this gate was GREEN on Windows (the
    # ignored file exists locally) and RED on every CI run since the gate
    # was born - masked for one run by the tee-swallowed exit code CI-1's
    # follow-on fixed, then failing every push after.
    local_only = _deliberately_untracked(root, set(dangling))
    noted = {k: dangling.pop(k) for k in local_only if k in dangling}
    if dangling:
        rep.fail('paths',
                 '%d doc path(s) are named but do not exist. A dead pointer '
                 'reads as "the reasoning is written down somewhere" when it '
                 'is not:\n' % len(dangling)
                 + '\n'.join('        %-52s named by %s'
                             % (k, ', '.join(sorted(v)[:3]))
                             for k, v in sorted(dangling.items())))
    else:
        detail = ('every doc path named across %d source/doc file(s) '
                  'resolves' % scanned)
        if noted:
            detail += ('; %d reference(s) point at deliberately gitignored '
                       'local artifacts, absent from a fresh clone by '
                       'design: %s'
                       % (len(noted), ', '.join(sorted(noted))))
        rep.ok('paths', detail)


def _deliberately_untracked(root, refs):
    """The subset of `refs` that .gitignore declares local-only. Empty on
    any git error or absence - so an unanswerable question leaves every
    ref a FAILURE, never a quiet pass.

    NUL-terminated (-z, bytes) on purpose: text-mode stdin on Windows
    translates the joining LF to CRLF, so with 2+ paths the first one
    reaches git with a trailing CR and matches nothing - measured while
    proving this function (the single-path probe worked, the two-path
    CONTROL did not). Bytes + NUL behave identically on every platform."""
    if not refs:
        return set()
    payload = ('\0'.join(sorted(refs)) + '\0').encode('utf-8')
    try:
        r = subprocess.run(['git', 'check-ignore', '--stdin', '-z'],
                           cwd=root, input=payload,
                           capture_output=True, timeout=30)
    except Exception:
        return set()
    if r.returncode not in (0, 1):   # 128 = fatal: not a repo / bad args
        return set()
    return {p.decode('utf-8', 'replace')
            for p in (r.stdout or b'').split(b'\0') if p}


DOC_MAP = os.path.join('docs', 'DOC_MAP.md')

MAP_HEADER = """<!-- GENERATED FILE - DO NOT EDIT BY HAND.
     Produced from docs/DOC_REGISTRY.jsonl by
     `python scripts/doc_consistency.py --write-map`, and verified on every
     preship run. Edit the REGISTRY, then regenerate. Hand-editing this file
     is pointless: the next check will report it as stale. -->

# The documentation map

Every doc in this repo, by what it is FOR. Status is data, not prose:
it lives in `docs/DOC_REGISTRY.jsonl` and is enforced by
`scripts/doc_consistency.py`.

- **GOVERNS** - obey it now.
- **REFERENCE** - consult when relevant. Factual, not directive.
- **HISTORICAL** - a record of finished work. NEVER orient on it. Each one
  says what closed it.
- **UNCLASSIFIED** - nobody has decided yet. This count may only shrink.

Nothing here is deleted or moved. 51 source files carry provenance
pointers to these docs by path (measured 2026-08-29); moving them would
turn every one of those into a dead end, so status is carried as DATA
instead of by folder.
"""


def render_map(rows):
    out = [MAP_HEADER]
    for status in STATUSES:
        group = sorted((r for r in rows if r.get('status') == status),
                       key=lambda r: r['path'])
        out.append('')
        out.append('## %s (%d)' % (status, len(group)))
        out.append('')
        out.append('| Doc | What it is | %s |'
                   % ('Closed by' if status == 'HISTORICAL' else 'Notes'))
        out.append('|---|---|---|')
        for r in group:
            out.append('| `%s` | %s | %s |'
                       % (r['path'], r.get('purpose', ''),
                          r.get('closed_by', '')))
    out.append('')
    return '\n'.join(out)


def check_map(root, rows, rep):
    """docs/DOC_MAP.md is GENERATED from the registry. If it has drifted,
    the human-readable view and the machine-readable one disagree - which
    is the two-sources-of-truth problem this whole file exists to end."""
    want = render_map(rows)
    have = read(root, DOC_MAP)
    if have is None:
        rep.fail('map', 'docs/DOC_MAP.md is missing. Regenerate it: '
                        'python scripts/doc_consistency.py --write-map')
    elif have.replace('\r\n', '\n') != want:
        rep.fail('map',
                 'docs/DOC_MAP.md is STALE - it disagrees with '
                 'docs/DOC_REGISTRY.jsonl. Do not hand-edit it; edit the '
                 'registry and run: python scripts/doc_consistency.py '
                 '--write-map')
    else:
        rep.ok('map', 'docs/DOC_MAP.md matches the registry')


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=DEFAULT_ROOT)
    # Point THIS registry at ANOTHER checkout. That is how gate 1 works for
    # this item: the sprint plan requires the checker to reproduce the known
    # stale sites in an older tree, and an older tree has no registry of its
    # own. Coverage findings against an old tree are expected and are
    # reported as what they are.
    ap.add_argument('--registry', default='',
                    help='Use this registry file instead of the one inside '
                         '--root (for checking an older checkout).')
    ap.add_argument('--summary', action='store_true')
    ap.add_argument('--write-map', action='store_true',
                    help='Regenerate docs/DOC_MAP.md from the '
                         'registry and exit.')
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)

    if not os.path.isdir(root):
        print('doc_consistency: CHECKER CANNOT RUN - --root %s is not a '
              'directory. Exit 2, not a pass: a checker that cannot see the '
              'tree has checked nothing.' % root)
        return 2

    rows, err = load_registry(root, args.registry)
    if rows is None:
        print('doc_consistency: CHECKER CANNOT RUN - %s' % err)
        print('  This is exit 2, not a pass: with no registry there is '
              'nothing to check against, and reporting green would be the '
              'vacuum GATE-TRUTH-1 exists to stop.')
        return 2

    if args.write_map:
        dest = os.path.join(root, DOC_MAP)
        with io.open(dest, 'w', encoding='ascii', newline='') as fh:
            fh.write(render_map(rows))
        print('wrote %s from %d registry entr(y/ies)' % (DOC_MAP, len(rows)))
        return 0

    rep = Report()
    by_path, dirs, real = check_coverage(root, rows, rep)
    check_status(rows, rep)
    check_cross_refs(root, by_path, dirs, real, rep)
    check_context_file_size(root, rep)
    check_supersession(root, by_path, dirs, real, rep)
    check_paths(root, rows, rep)
    check_map(root, rows, rep)

    counts = {}
    for st in STATUSES:
        counts[st] = sum(1 for r in rows if r.get('status') == st)

    print('doc_consistency: %s' % root)
    print('  estate: %d markdown file(s) under docs/ + root; registry '
          'declares %d entr(y/ies)' % (len(real), len(rows)))
    print('  %s' % ', '.join('%s %d' % (s, counts[s]) for s in STATUSES))
    if not args.summary:
        for line in rep.lines:
            print(line)
    print('== doc_consistency: %d check line(s), %d failed, %d warned =='
          % (len(rep.lines), len(rep.fails), len(rep.warns)))
    if rep.fails:
        print('DOCS NOT CONSISTENT. Fix the registry or the doc - do not '
              'widen the checker to make this green.')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
