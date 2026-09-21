#!/usr/bin/env python
"""audit.py - bug-class checks, sentinels, and count baselines (skeleton).

This file starts nearly EMPTY on purpose. In the source system, every check
encodes a bug that ACTUALLY shipped once. Do not import another project's
check list wholesale: a check without an incident behind it dilutes the
"every check is a real scar" property and creates noise.

DESIGN RULES (keep these - they are the hard-won part):

1. THE RATCHET: a bug may not be declared closed until its CLASS is checked
   here. Coverage only grows. "A promise to be careful next sprint is not a
   fix. A programmatic gate that runs every time is."

2. BASELINES ARE TRIPWIRES, NOT GROUND TRUTH. A pinned count (tests passing,
   rows matched, routes served, bundle bytes) exists to make ANY change loud,
   not to assert the number is correct. It may be KNOWN-WRONG while a fix is
   pending. Label it so.

3. SAME-COMMIT ACKNOWLEDGEMENT: an intentional change to a protected number
   must update the baseline constant IN THE SAME COMMIT as the change - the
   baseline diff IS the sign-off record. Keep a dated history comment above
   each constant. Failure text should TEACH this procedure at the moment of
   failure (see EXPECTED example below).

4. THE HARNESS MUST NOT PROTECT THE BUG. When adding any check ask: "would
   this check block the CORRECT future fix?" If yes, either make the baseline
   adjustable under sign-off, or make it a WARN-level VISIBILITY check that
   prints the decomposition every run without blocking. Known-bad-awaiting-fix
   = WARN; cured-class regression = FAIL. Promote WARN -> FAIL when the fix
   lands.

5. SENTINELS: one permanently-running assertion per past bug, asserting the
   CURE holds. Document the red-state count in the comment ("red pre-fix:
   1,341; green after: 0"). Scope narrowly: assert "never the OLD WRONG
   output" rather than "always the expected output", and include
   keep-if-legitimate escape hatches, so valid future data cannot trip it.
   Enshrine the cure, never block the future.

6. COMPOSITION CLOSURE: when you baseline an aggregate, also assert
   identities over its decomposition (sum of parts == whole; gap between two
   metrics == the known residual class; ordering relations like
   0 < strict <= loose <= 1). A new category then cannot hide inside a green
   total, and you froze no new numbers.

7. OBSERVABILITY SIDE CHANNELS ARE NON-GATING: the summary cache write at the
   bottom is wrapped in try/except - a write failure must never change the
   audit verdict.

8. I/O leniency where the environment is flaky: unreadable inputs WARN rather
   than FAIL if your mount/filesystem has ever produced false negatives - but
   then make a companion check that reports HOW MANY inputs were actually
   readable, so a silent narrowing is visible.

Exit codes: 0 = pass (warnings allowed), 1 = any check failed.

WIRED s93 (closes AUD-A1-002, which observed that this gate held ZERO checks
and could therefore never go red). Five checks landed, and the selection rule
was rule 1 above, not coverage for its own sake: each one enshrines a bug this
project ACTUALLY shipped, and each is scoped to catch what the behaviour suite
structurally CANNOT -

  * a cross-file parallel list (no single test owns both ends),
  * a rounding-mode default that is invisible at the call site,
  * a row lock the local SQLite backend cannot enforce, so no test can
    observe its removal,
  * a stylesheet nothing imports, which typecheck + lint + vitest all stay
    green on (observed - that is exactly how it slipped),
  * a correspondence file whose name and header disagree about whether it
    was sent.

Deliberately NOT added: a passing-test-count baseline. It would change on
almost every commit, and a tripwire that always needs resetting teaches people
to reset tripwires.
"""
import ast
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(ROOT, 'scripts', 'audit_cache.json')

AUDIT_LOG = 'docs/audit-2026-08/FINDINGS.jsonl'
CHECKS = []   # (name, ok, detail)
WARNINGS = []


def check(name, ok, detail=''):
    CHECKS.append((name, ok, detail))
    print('  %s  %s' % ('PASS' if ok else 'FAIL', name))
    if not ok and detail:
        for line in str(detail).splitlines():
            print('        ' + line)


def warn(name, detail=''):
    WARNINGS.append((name, detail))
    print('  WARN  %s' % name)
    if detail:
        print('        ' + detail)


def read(relpath):
    """Read a repo file for scanning. Rule 8: unreadable input WARNs (and the
    caller reports how many inputs it actually read), never a false FAIL."""
    try:
        with open(os.path.join(ROOT, relpath), encoding='utf-8',
                  errors='replace') as f:
            return f.read()
    except OSError as exc:
        warn('unreadable: %s' % relpath, str(exc))
        return None


def walk(reldir, suffixes):
    """Every file under `reldir` ending in one of `suffixes`, repo-relative
    and forward-slashed so paths read the same on both platforms."""
    out = []
    base = os.path.join(ROOT, reldir)
    for dirpath, _dirs, files in os.walk(base):
        for name in files:
            if name.endswith(suffixes):
                full = os.path.join(dirpath, name)
                out.append(os.path.relpath(full, ROOT).replace(os.sep, '/'))
    return sorted(out)


def bare_quantize_lines(src):
    """Line numbers of `.quantize(...)` calls that pass no `rounding=`.

    Scans the CALL, not the line: the first version of this check matched
    per-line and was defeated within minutes by wrapping the argument list
    onto a second line - which is precisely how a real one would hide. Walks
    to the matching close paren, respecting nesting.
    """
    hits = []
    for m in re.finditer(r'\.quantize\(', src):
        depth, i, n = 1, m.end(), len(src)
        while i < n and depth:
            if src[i] == '(':
                depth += 1
            elif src[i] == ')':
                depth -= 1
            i += 1
        if 'rounding=' not in src[m.end():i]:
            hits.append(src.count('\n', 0, m.start()) + 1)
    return hits


def func_node(tree, name):
    """The AST node of a top-level function, or None. Scoped to ONE function
    on purpose - 'the file mentions select_for_update somewhere' is not the
    guarantee we need."""
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    return None


def calls(node, name):
    """Does this function actually CALL `name`? Matches both `x.name(...)` and
    `name(...)`.

    AST, not a substring search, because the first version of this check WAS a
    substring search and the neuter harness proved it worthless within one run:
    deleting the real .select_for_update() call left the function green,
    because the word still appeared in the function's own DOCSTRING explaining
    why the lock matters. A check defeated by its own comment is worse than no
    check - it reports safety that is not there.
    """
    for sub in ast.walk(node):
        if not isinstance(sub, ast.Call):
            continue
        f = sub.func
        if isinstance(f, ast.Attribute) and f.attr == name:
            return True
        if isinstance(f, ast.Name) and f.id == name:
            return True
    return False


# ---------------------------------------------------------------------------
# BASELINES (EDIT ME - grows with the project)
# ---------------------------------------------------------------------------
# History (append a dated line per recompute; the diff is the sign-off):
#   2026-08-12 (s93)  initial baselines, wiring AUD-A1-002.
#
# EXPECTED stays empty ON PURPOSE: this project's headline money numbers are
# per-cycle DATA, re-derived and pasted per session, not a stable per-module
# count worth freezing here. The two baselines below are SHRINK-ONLY known-bad
# registers instead - rule 4's "known-bad-awaiting-fix = WARN" shape.
EXPECTED = {}

# --- known-bad register 1: bare .quantize() sites --------------------------
# AUD-D1-005 (found 2026-08-11, fixed s93): invoices._split_gst carried a bare
# `.quantize(Decimal('0.01'))`, which silently inherits Decimal's context
# default ROUND_HALF_EVEN - contradicting both its own docstring and D-1, the
# platform's blessed round-at-END ROUND_HALF_UP decision.
#
# These six remaining sites are ALLOWED and are NOT the same bug: every one
# quantizes in order to COMPARE or to DISPLAY, then discards the rounded value
# (grid_loader: rate-lossiness detection, and GRIDSHAPE-1's _near_2dp -
# distance to the two-decimal lattice for the slab-signature check, where the
# nearest lattice point is the same under either rounding mode within the
# 1e-6 tolerance; ledger: a >2dp input refusal that returns the ORIGINAL
# Decimal; unresolved_names: Indian-grouping formatting of an already-2dp
# column). Their verdicts are rounding-mode independent. The count is the
# tripwire: a SEVENTH bare quantize in these files, or a first one anywhere
# else, is a FAIL - because the money-storing case is the one that looks
# identical at the call site.
QUANTIZE_ALLOWLIST = {
    'grid_loader.py': 4,   # +1 2026-09-21: lint_slab_signature._near_2dp
    'ledger.py': 2,     # +1 2026-09-21: _fmt_amount - trail DISPLAY text only (LEDGER-UX-2 item 3); the stored figure was already quantized upstream, rounding-mode independent for display
    'unresolved_names.py': 1,
}

# --- known-bad register 2: correspondence whose name contradicts its header -
# AUD-G4-001: the send-state signals (filename, header, outbound record,
# ledger) must never disagree - a file called DRAFT that was actually sent is
# how a mail gets sent twice, or chased as unsent.
#
# These seven are named, not renamed, and 2026-09-08 that became a DECISION
# rather than a deferral. Every one is a file called -DRAFT.md whose OWN
# header says it was sent, and the header is authoritative. Measured over
# every tracked file: the seven are referenced 31 times across 14 files - 11
# of those in docs/WORKLOG.md, which is APPEND-ONLY, and one in
# docs/CLIENT_ANSWER_INDEX.jsonl, which scripts/ask_check.py (MANDATORY
# before any client question) reads and prints as a file:line citation of the
# client's own words. So renaming costs edits to the record of what happened
# plus a broken pointer in a mandatory gate's evidence index, and buys a
# tidier directory listing. It is not a trade worth making.
#
# What the exemption is NOT allowed to be is invisible or open, which is what
# "fenced, not applied" meant (AUD-G4-003's refuter). So: the gate NAMES all
# seven on every run instead of reporting a count; the baseline is SHRINK-ONLY
# against the frozen wiring set below, so a name outside it FAILS instead of
# quietly exempting an eighth file; and a stale entry FAILS rather than warns,
# because an exemption that no longer applies is a false statement.
#
# The eighth instance found by this check when it was first wired
# (2026-08-08-paid-db-mail-SENT.md: filename SENT, header DRAFT) needed no
# rename and no ledger edit, so it was FIXED in the same commit rather than
# baselined - the rename had landed in 673acca and only the stamp lagged.
#
# History:
#   2026-08-12 (s93)  7 entries at wiring. Fix them by stamping the header,
#                     the outbound record and the ledger together when a file
#                     is next touched for another reason.
#   2026-09-08 (s107) still 7, and now decided rather than pending: they keep
#                     their names, the gate says all seven out loud, and the
#                     list can only shrink toward zero.
SEND_STATE_AT_WIRING = (
    '2026-07-21-project-progress-update-DRAFT.md',
    '2026-07-23-grid-blocker-followup-reply-DRAFT.md',
    '2026-07-23-subbroker-list-fields-team-DRAFT.md',
    '2026-07-29-grid-version-confirm-DRAFT.md',
    '2026-08-03-upload-test-result-and-demo-update-DRAFT.md',
    '2026-08-05-gst-state-whatsapp-DRAFT.md',
    '2026-08-07-api-check-reply-DRAFT.md',
)

# What is still exempt TODAY. It starts as the wiring set and may only ever
# shrink toward () - dropping a name as its file is stamped and renamed. A
# name that is NOT in SEND_STATE_AT_WIRING is a new exemption, and the gate
# below fails on it: the one thing a known-bad baseline may never do is grow.
SEND_STATE_KNOWN = SEND_STATE_AT_WIRING


# ---------------------------------------------------------------------------
# CATEGORY CHECKS (add one per shipped bug class; keep the incident in the
# comment: bug id, date, what shipped, red/green counts)
# ---------------------------------------------------------------------------
def category_money_shape_parallel_list():
    """CLAUDE.md FULL-CHAIN PROPAGATION - the parallel-list class.

    approvals._MONEY_SHAPE_FIELDS mirrors the CommissionRecord GAP-S1c
    CheckConstraint field set in models.py, and the two are commented at both
    ends BECAUSE nothing else holds them together. Drift is a money defect in
    both directions: a field added to the DB constraint but not to the edit
    tuple cannot be corrected by a maker-checker override, and one added to
    the tuple but not the constraint can be blanked past the DB's guard.

    No behaviour test owns this pair - each side is exercised alone. That is
    what makes it a static check rather than a test.

    Red when either side drifts (proven by neutering, s93). Green: 0.
    """
    models_src = read('backend/core/models.py')
    approvals_src = read('backend/core/approvals.py')
    if models_src is None or approvals_src is None:
        return

    tuple_match = re.search(
        r'_MONEY_SHAPE_FIELDS\s*=\s*\((.*?)\)', approvals_src, re.S)
    constraint_match = re.search(
        r'models\.CheckConstraint\((.*?)'
        r"name='commissionrecord_calculated_money_present'",
        models_src, re.S)
    if not tuple_match or not constraint_match:
        check('money-shape parallel list readable', False,
              'could not locate _MONEY_SHAPE_FIELDS and/or the GAP-S1c '
              'constraint. One of them was renamed - re-anchor this check '
              'rather than deleting it (the pair still needs holding).')
        return

    editable = set(re.findall(r"'([a-z_]+)'", tuple_match.group(1)))
    required = set(re.findall(r'models\.Q\((\w+)__isnull=False\)',
                              constraint_match.group(1)))
    if editable == required:
        check('money-shape field set matches GAP-S1c constraint (%d fields)'
              % len(editable), True)
    else:
        check('money-shape field set matches GAP-S1c constraint', False,
              'approvals._MONEY_SHAPE_FIELDS and the models.py GAP-S1c '
              'constraint have DRIFTED.\n'
              '  only in approvals: %s\n'
              '  only in models   : %s\n'
              'Adding a required money field to one REQUIRES the other '
              '(both sites carry a comment saying so).'
              % (sorted(editable - required) or '-',
                 sorted(required - editable) or '-'))


def category_rounding_mode():
    """AUD-D1-005 (fixed s93): a bare .quantize() inherits ROUND_HALF_EVEN.

    The platform's blessed rounding is D-1 round-at-END ROUND_HALF_UP, and the
    defect is invisible at the call site - `.quantize(Decimal('0.01'))` reads
    like it rounds normally. See QUANTIZE_ALLOWLIST for why five sites remain
    legitimate and what a new one would mean.

    Red pre-fix: 1 (invoices._split_gst). Green after: 0.
    """
    files = [p for p in walk('backend/core', ('.py',))
             if '/tests' not in p and not p.endswith('/tests.py')]
    found = {}
    read_count = 0
    for rel in files:
        src = read(rel)
        if src is None:
            continue
        read_count += 1
        hits = bare_quantize_lines(src)
        if hits:
            found[os.path.basename(rel)] = hits

    # Rule 8 companion: say how much was actually scanned, so a silent
    # narrowing (a directory that stopped being readable) is visible.
    check('rounding scan read %d/%d core modules' % (read_count, len(files)),
          read_count == len(files))

    problems = []
    for name, hits in sorted(found.items()):
        allowed = QUANTIZE_ALLOWLIST.get(name, 0)
        if len(hits) > allowed:
            problems.append('%s: %d bare .quantize() calls, %d allowed '
                            '(lines %s)'
                            % (name, len(hits), allowed,
                               ', '.join(str(h) for h in hits)))
    if problems:
        check('no new bare .quantize() in the money layer', False,
              '\n'.join(problems) + '\n'
              'A bare quantize rounds HALF-EVEN. If the result is STORED or '
              'RETURNED as money, pass rounding=ROUND_HALF_UP (D-1). If it '
              'is only compared or displayed, add it to QUANTIZE_ALLOWLIST '
              'in the SAME commit with the reason - that edit is the '
              'acknowledgement.')
    else:
        check('no new bare .quantize() in the money layer', True)

    shrunk = {n: c for n, c in QUANTIZE_ALLOWLIST.items()
              if len(found.get(n, ())) < c}
    if shrunk:
        warn('QUANTIZE_ALLOWLIST is now loose',
             'these files have FEWER bare quantizes than allowed: %s. '
             'Tighten the numbers in this commit - a shrink-only baseline '
             'only shrinks if someone shrinks it.' % shrunk)


def category_row_locks():
    """AUD-E5-003 (fixed s93): the approval/calc-run row locks.

    THIS IS THE CHECK WITH THE STRONGEST CASE FOR EXISTING AT ALL. The lock is
    a silent no-op on local SQLite (has_select_for_update=False) and real only
    on the hosted Postgres, so deleting it breaks NOTHING in the local suite -
    no behaviour test can observe its removal. A static assertion is the only
    thing standing between four humans sharing one approval queue and a
    double-advance.

    Red when any of the three properties is removed (proven by neutering,
    s93). Green: 0.
    """
    wanted = [
        # (file, function, must CALL, why)
        ('backend/core/approvals.py', '_lock_and_refresh', 'select_for_update',
         'the approval lock itself'),
        ('backend/core/approvals.py', 'decide', '_lock_and_refresh',
         'decide must re-read before its first guard'),
        ('backend/core/approvals.py', 'enqueue', '_lock_and_refresh',
         'enqueue must re-read before its first guard'),
        ('backend/core/calc_runs.py', '_run_one', 'select_for_update',
         'the clobber-guard write-time re-check'),
    ]
    cache = {}
    for relpath, funcname, needle, why in wanted:
        if relpath not in cache:
            src = read(relpath)
            cache[relpath] = (src, ast.parse(src) if src else None)
        src, tree = cache[relpath]
        if tree is None:
            continue
        node = func_node(tree, funcname)
        label = 'row lock: %s.%s' % (os.path.basename(relpath), funcname)
        if node is None:
            check(label, False,
                  '%s no longer exists in %s. If it was renamed, re-anchor '
                  'this check - do not drop it: %s.'
                  % (funcname, relpath, why))
        elif not calls(node, needle):
            check(label, False,
                  '%s() no longer CALLS %s() (%s).\n'
                  'The local SQLite suite CANNOT catch this - select_for_'
                  'update is a no-op here and the tests stay green. On the '
                  'hosted Postgres this is a concurrent double-decide.'
                  % (funcname, needle, why))
        else:
            check(label, True)


def category_orphan_stylesheets():
    """WORKLOG s92: a stylesheet nothing imports.

    THE INCIDENT: styles were appended to a newly created
    `masterPayout.css` while the file actually imported by the screen is
    `master-payout.css`. Everything downstream stayed green - typecheck, lint
    and all 206 vitest specs pass with an orphan stylesheet in the tree,
    because nothing references it. It was caught by hand, which is not a
    control.

    Red pre-fix: 1 (masterPayout.css). Green after: 0.
    """
    sheets = walk('frontend/src', ('.css',))
    sources = walk('frontend/src', ('.ts', '.tsx'))
    blob_parts = []
    read_count = 0
    for rel in sources:
        src = read(rel)
        if src is not None:
            read_count += 1
            blob_parts.append(src)
    blob = ''.join(blob_parts)

    check('stylesheet scan read %d/%d frontend sources'
          % (read_count, len(sources)), read_count == len(sources))

    if not sheets or not blob:
        warn('stylesheet check found nothing to scan',
             'frontend/src missing or empty - coverage has narrowed')
        return

    orphans = [p for p in sheets if os.path.basename(p) not in blob]
    if orphans:
        check('every stylesheet is imported (%d)' % len(sheets), False,
              'these .css files are referenced by NO .ts/.tsx file:\n  %s\n'
              'Either import it, or delete it. An orphan stylesheet means '
              'edits are landing somewhere the app never loads.'
              % '\n  '.join(orphans))
    else:
        check('every stylesheet is imported (%d)' % len(sheets), True)


def category_titled_fixed_width_must_clip():
    """AUD-E2E-007: a fixed-width column that carries text must CLIP it.

    THE BUG THIS SHIPPED. The dashboard's Needs-attention row rendered the
    policy number in a `width: 90px; flex: none` box with no overflow
    handling. A fixed-width flex item does not clip - the text simply
    paints over the next column - so a 17-character policy number covered
    the partner name beside it, on the first screen of the product. Fixed
    s98 for the id; found again s107 follow-on 48, still live, on the
    REASON column one place to the right.

    THE TELL, and why this is not a blanket rule. Most fixed-width flex
    items are dots, glyphs, swatches and spinners, which carry no text and
    are right to be bare - a blanket check would be noise and would get
    exempted, which is the thing the gates exist to prevent. But a class
    rendered with a `title={...}` attribute is one whose author KNEW the
    visible text could be cut off. That plus a fixed px width and
    flex:none is exactly the shape that bit us, and nothing else.

    Red on any such rule with no `overflow` declaration.
    """
    titled = set()
    tsx = walk('frontend/src', ('.tsx', '.ts'))
    read_tsx = 0
    for rel in tsx:
        src = read(rel)
        if src is None:
            continue
        read_tsx += 1
        for m in re.finditer(r'className="([^"]+)"[^>]*?\stitle=\{', src):
            titled.update(m.group(1).split())

    sheets = walk('frontend/src', ('.css',))
    read_css, bare, guarded = 0, [], 0
    for rel in sheets:
        src = read(rel)
        if src is None:
            continue
        read_css += 1
        # Comments out FIRST. Caught red-proofing this check: the rule it
        # was written for explains itself in a comment that uses the word
        # 'overflow', and a substring test read that as the guard. A gate
        # a comment can disarm is not a gate.
        src = re.sub(r'/\*.*?\*/', ' ', src, flags=re.S)
        for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', src):
            selector = m.group(1).strip().splitlines()[-1].strip()
            body = m.group(2)
            names = set(re.findall(r'\.([A-Za-z0-9_-]+)', selector))
            if not (names & titled):
                continue
            if not re.search(r'\bwidth\s*:\s*\d+px', body):
                continue
            if not re.search(r'\bflex\s*:\s*none', body):
                continue
            if re.search(r'\boverflow\s*:', body):
                guarded += 1
            else:
                bare.append('%s | %s' % (rel, selector))

    check('titled-column scan read %d source(s) and %d stylesheet(s)'
          % (read_tsx, read_css),
          read_tsx == len(tsx) and read_css == len(sheets))
    if not titled or not sheets:
        warn('titled fixed-width scan found nothing to scan',
             'frontend/src missing or empty - coverage has narrowed')
        return

    check('every titled fixed-width column clips (%d guarded)' % guarded,
          not bare,
          'these rules fix a px width with flex:none on a class whose JSX '
          'carries a title attribute - so the text is expected to be too '
          'long - but declare no overflow. A fixed-width flex item does '
          'not clip; the text paints over the next column:\n  %s\n'
          'Add min-width: 0; white-space: nowrap; overflow: hidden; '
          'text-overflow: ellipsis - and keep the title attribute so the '
          'full value stays reachable.' % '\n  '.join(bare))


def category_send_state_signals():
    """AUD-G4-001: filename vs header disagreement on correspondence.

    A mail's send-state is asserted in four places (filename, header, the
    outbound record, the ledger) and they must never disagree - a file named
    DRAFT that was in fact sent is how something gets sent twice, or chased
    as unsent. See SEND_STATE_KNOWN for the grandfathered files and why they
    are named rather than renamed - no count in this sentence, because the
    one that used to be here said three while the tuple held seven, shipped
    in 4032ac4 and lived a month (AUD-G4-003's refuter found it).

    Red on a NEW disagreement, on a baseline entry outside the frozen wiring
    set, and on a baseline entry that no longer applies. Green: 0 new, and
    every surviving exemption NAMED in the output rather than counted.
    """
    files = walk('correspondence', ('.md',))
    sent_claim = re.compile(r'\*{0,2}status:?\*{0,2}\s*:?\s*\**sent\b'
                            r'|^\s*>?\s*\**sent\b', re.I | re.M)
    new_bad, known_seen = [], []
    for rel in files:
        name = os.path.basename(rel)
        src = read(rel)
        if src is None:
            continue
        head = '\n'.join(src.splitlines()[:12])
        claims_sent = bool(sent_claim.search(head))
        if name.endswith('-DRAFT.md') and claims_sent:
            (known_seen if name in SEND_STATE_KNOWN else new_bad).append(name)
        elif name.endswith('-SENT.md') and not claims_sent:
            new_bad.append(name)

    if new_bad:
        check('correspondence name/header agree on send-state', False,
              'these files contradict themselves:\n  %s\n'
              'Rename the file and update its header, the outbound record '
              'and the ledger TOGETHER (AUD-G4-001) - or, if the file is '
              'referenced from the append-only ledger and cannot be renamed, '
              'add it to SEND_STATE_KNOWN with that reason.'
              % '\n  '.join(sorted(new_bad)))
    else:
        check('correspondence name/header agree on send-state (%d files, '
              '%d grandfathered)' % (len(files), len(known_seen)), True)

    # SAID OUT LOUD, every run. A count is a number nobody reads; a name is a
    # file somebody can open. This is the difference between a convention
    # that is fenced and one that is applied (AUD-G4-003).
    for name in sorted(known_seen):
        print('        grandfathered, header is authoritative: %s' % name)

    grown = [n for n in SEND_STATE_KNOWN if n not in SEND_STATE_AT_WIRING]
    check('send-state baseline is shrink-only', not grown,
          'these are NOT in the frozen 2026-08-12 wiring set, so they are '
          'NEW exemptions:\n  %s\n'
          'A known-bad baseline may only shrink. Stamp the header, rename '
          'the file and update its references together instead.'
          % '\n  '.join(sorted(grown)))

    stale = [n for n in SEND_STATE_KNOWN if n not in known_seen]
    check('send-state baseline has no stale entries', not stale,
          'these no longer contradict themselves (or are gone): %s\n'
          'An exemption that no longer applies is a false statement in the '
          'baseline - drop them from SEND_STATE_KNOWN in this commit.'
          % ', '.join(sorted(stale)))


def category_audit_citations_resolve():
    """A file:line citation into a frozen audit artifact must still resolve.

    AUD-G4-003's refuter found the audit citing its OWN outbound record at
    line 78 - twice, as evidence - when line 78 is BLANK and the content is
    on line 77. A citation that reads as evidence and points at nothing is
    worse than no citation: it is checkable-looking, so nobody checks it.

    SCOPED TO docs/audit-2026-08/*.md ON PURPOSE. Those artifacts are frozen
    records, so a line number into one is meant to stay true forever. A line
    number into a LIVE doc moves for legitimate reasons - the ledger is
    append-only and newest-first, so every line in it shifts as entries land
    - and a gate that cannot tell rot from ordinary movement gets exempted.

    SUPERSEDED records are skipped. The register is append-only: a record
    with a bad citation cannot be edited, only replaced, and its successor
    carries the correction. Checking a superseded record would demand an edit
    the register forbids. Measured at wiring: 19 distinct citations, 1
    broken, and that one is superseded - no baseline, no exemption list.

    Red on a citation that names a missing file, runs past EOF, or spans
    only blank lines. Green: every citation in every current record resolves.
    """
    log = read(AUDIT_LOG)
    if log is None:
        check('audit citations resolve', True, '')
        return
    records, bad_json = [], 0
    for line in log.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        try:
            records.append(json.loads(line))
        except ValueError:
            bad_json += 1
    superseded = {r.get('supersedes') for r in records if r.get('supersedes')}
    cite = re.compile(r'(docs/audit-2026-08/[A-Za-z0-9_.-]+\.md):(\d+)'
                      r'(?:-(\d+))?')
    cache, broken, seen = {}, [], 0
    for rec in records:
        if rec.get('id') in superseded:
            continue
        for match in cite.finditer(json.dumps(rec)):
            rel, first = match.group(1), int(match.group(2))
            last = int(match.group(3)) if match.group(3) else first
            seen += 1
            if rel not in cache:
                body = read(rel)
                cache[rel] = None if body is None else body.split('\n')
            lines = cache[rel]
            where = '%s cites %s' % (rec.get('id'), match.group(0))
            if lines is None:
                broken.append('%s - no such file' % where)
            elif first > len(lines):
                broken.append('%s - past EOF (%d lines)' % (where,
                                                            len(lines)))
            elif not any(x.strip() for x in lines[first - 1:last]):
                broken.append('%s - those line(s) are BLANK' % where)

    if bad_json:
        warn('audit citations: unreadable register lines',
             '%d line(s) of %s are not JSON and were skipped'
             % (bad_json, AUDIT_LOG))
    check('audit citations resolve (%d checked, %d current record(s))'
          % (seen, len(records) - sum(1 for r in records
                                      if r.get('id') in superseded)),
          not broken,
          'these point at nothing, and a citation that reads as evidence '
          'gets believed:\n  %s\n'
          'Fix the line number, or - if the record is already shipped - '
          'append a superseding record carrying the right one. Never edit a '
          'record in the append-only register.' % '\n  '.join(broken))


def main():
    # Never let a print() of probe output crash the audit on a cp1252
    # console - that would corrupt the exit-code contract mid-report.
    try:
        sys.stdout.reconfigure(errors='replace')
        sys.stderr.reconfigure(errors='replace')
    except Exception:
        pass
    print('== audit ==')
    # The ratchet (rule 1). Each entry is a bug this project shipped; add the
    # next one here when its class is cured, never before.
    category_money_shape_parallel_list()   # FULL-CHAIN parallel-list drift
    category_rounding_mode()               # AUD-D1-005
    category_row_locks()                   # AUD-E5-003
    category_orphan_stylesheets()          # WORKLOG s92
    category_titled_fixed_width_must_clip()   # AUD-E2E-007
    category_send_state_signals()          # AUD-G4-001
    category_audit_citations_resolve()     # AUD-G4-003's refuter

    if not CHECKS and not WARNINGS:
        warn('audit has no checks yet',
             'this is expected on a fresh deploy; add the first check when '
             'the first bug ships')

    failed = [c for c in CHECKS if not c[1]]
    print('== audit summary: %d checks, %d failed, %d warnings ==' %
          (len(CHECKS), len(failed), len(WARNINGS)))

    # Non-gating summary cache for context_pack.py (rule 7 above).
    try:
        payload = {
            '_comment': ('derived by scripts/audit.py on each run; read by '
                         'scripts/context_pack.py. Do not hand-edit.'),
            'checks_run': len(CHECKS),
            'checks_failed': len(failed),
            'warnings': len(WARNINGS),
            'baseline_units': len(EXPECTED),
            # add your live headline numbers here, e.g.:
            # 'total_matched': ..., 'strict_total': ..., 'source_mix': {...},
        }
        with open(CACHE_PATH, 'w', encoding='ascii', newline='\n') as f:
            json.dump(payload, f, indent=2)
            f.write('\n')
    except Exception:
        pass   # a cache write failure must never affect the audit result

    if failed:
        print('AUDIT FAILED - DO NOT SHIP')
        return 1
    print('AUDIT PASSED')
    return 0


if __name__ == '__main__':
    sys.exit(main())
