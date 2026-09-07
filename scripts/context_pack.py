#!/usr/bin/env python
"""context_pack.py - deterministic session-start context pack.

Wired as a Claude Code SessionStart hook with matcher "startup|resume|compact"
(see claude-config/settings.json). Its stdout is injected into the model's
context at session start, on resume, and - critically - AFTER EVERY
COMPACTION. Compaction mechanics are unforgiving: only the system prompt, the
root CLAUDE.md, and auto-memory survive; everything else silently evaporates.
Re-injecting a GENERATED pack on the 'compact' matcher is the cure.

CONTRACTS (keep these):
- ALWAYS exit 0. A SessionStart hook must never block a session; on any
  internal error print a DEGRADED banner pointing at the ledger instead.
- Assembled deterministically from on-disk state - never hand-written, so it
  cannot drift the way hand-maintained context files do.
- Hook stdout is capped (~10,000 chars per hook); target MAX_CHARS=9500 and
  trim with an explicit priority order + a visible truncation marker.
- ASCII-sanitized output (Windows consoles are often cp1252).
- The inner gate subprocess timeout (90s) stays BELOW the hook timeout (120s)
  so the pack degrades with a 'TIMED OUT' line instead of the whole hook
  being killed.

The pack reads the project ledger docs/WORKLOG.md and depends on its fixed
heading convention:
    '## 0. Working model'            <- injected verbatim (rules + seams)
    '## 6. Session log'              <- newest entry = the '### ' heading
                                        that RANKS newest (heading_rank)
Renaming those headings breaks this script and state_line.py; both degrade
to '(not found)' rather than crashing.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------
# PROJECT CONFIG (EDIT ME)
# ---------------------------------------------------------------------------
WORKLOG = os.path.join(ROOT, 'docs', 'WORKLOG.md')
DECISIONS = os.path.join(ROOT, 'docs', 'DECISIONS.md')
AUDIT_CACHE = os.path.join(ROOT, 'scripts', 'audit_cache.json')
PRESHIP = os.path.join(ROOT, 'scripts', 'preship.py')
PRESHIP_TIMEOUT = 90
MAX_CHARS = 9500
PROJECT_NAME = 'Concord'

# The newest session entry is written as one enormous '### ' heading line and
# WILL otherwise consume the entire budget - observed s94, where it truncated
# mid-sentence and left no room for anything else. Hard-cap it at source so the
# decisions register and the gates always get their slot. The full entry is one
# `python scripts/context_pack.py` away, or read the heading that
# `python scripts/state_line.py` names - NOT `grep '^### ' | head -1`,
# which is the newest entry only if the section happens to be in order.
NEWEST_MAX = 1400

# Standing reminders: the recurring traps of THIS project/environment.
# Every line should be re-earned per project; these defaults are the
# universal ones. Add environment facts (tool paths, encodings, forbidden
# heavy files) as you discover them.
REMINDERS = """\
- CHECK docs/DECISIONS.md BEFORE ASKING THE USER ANYTHING. If the answer is in
  the SETTLED table, asking is a rule violation. If it is in CONTESTED, say so
  and ask for the one confirming line - never pick a side silently.
- VERIFY BEFORE YOU STATE, not after. Do not report a finding, a defect or a
  count in a user-facing message until it has been checked first-hand. A
  half-checked finding announced early and corrected later reads as flip-
  flopping and destroys trust in every other number in the same message.
- Evidence over memory: every done/fixed/verified claim needs pasted command
  output or a diff, produced AFTER the last edit. No evidence = violation.
- Subagents do NOT see CLAUDE.md: restate the constraints in every delegation
  prompt; subagent output is a CLAIM until re-verified first-hand.
- If a gate fails or anything is unclear: STOP and say so. Never work around
  a failing check. One sprint per chat.
- Never read large generated artifacts into context - use the query probes.
- State moves under the chat: before any 'where are we' answer, re-read the
  newest WORKLOG session entry + git log --oneline -3 (not this pack - it is
  a snapshot).
- NO SILENT WRONG PAYOUT: a reconciliation mismatch, missing/ambiguous rate,
  or unresolved motor OD/TP basis goes to HOLD and is surfaced - never
  auto-coerced to a number. Suggest a correction; a human applies it.
- Seams (sign-off EVERY session before touching): (a) blessed calc logic,
  (b) external sends (email/MIS/invoice/payout), (c) real commission data.
- Rates/GST/TDS/tier/motor-basis are versioned + audited CONFIG, not code.
  Local dev is Windows-native: no Docker/WSL/Redis/Celery.
"""
# ---------------------------------------------------------------------------


def sanitize(text):
    return text.encode('ascii', 'replace').decode('ascii')


def read_worklog():
    if not os.path.exists(WORKLOG):
        return None
    with open(WORKLOG, 'r', encoding='utf-8', errors='replace') as f:
        return f.read()


def section_zero(worklog):
    # \Z alternative: section 0 may be the last/only '## ' section on a
    # fresh deploy - the lookahead must also match at end-of-file.
    m = re.search(r'^## 0\..*?(?=^## |\Z)', worklog, re.M | re.S)
    return m.group(0).strip() if m else '(working-model section not found)'


def heading_rank(heading, index=0):
    """How NEW a session heading is: (date, session, follow-on, -index).

    s107 follow-on 47 (AUD-E2E-009's residual): ranking by date alone left a
    same-date tie to FILE ORDER, and section 6 is newest-FIRST, so the tie
    went to the OLDER entry - the front page served follow-on 36 while HEAD
    was follow-on 46, nine entries stale. A heading says which session and
    which follow-on it is; that is the truth, under either convention. The
    base session entry ranks BELOW its own follow-ons (-1), and file order
    is the last resort, toward the EARLIER block (what "newest first"
    means). 'top-up N' is the older spelling of 'follow-on N' and ranks
    the same way."""
    date = re.match(r'\s*(\d{4}-\d{2}-\d{2})', heading)
    session = re.search(r'session\s+(\d+)', heading, re.I)
    # BOTH words the ledger has ever used for a within-session entry.
    # s107 follow-on 48: session 71's eight entries say 'top-up N', so on
    # 'follow-on' alone all nine of them ranked -1 - the same file-order
    # tie this function exists to remove. A bare 'top-up' / 'follow-on'
    # with no number is the FIRST one (the 71 sequence reads
    # base, top-up, top-up 2, ...), so it ranks 1, not -1.
    follow = re.search(r'(?:follow-on|top-up)\s*(\d+)?', heading, re.I)
    if follow is None:
        rank = -1
    else:
        rank = int(follow.group(1)) if follow.group(1) else 1
    return (date.group(1) if date else '',
            int(session.group(1)) if session else -1,
            rank,
            -index)


def newest_entry(worklog):
    """The session entry with the LATEST DATE - not the first one on the page.

    s98 (2026-08-15): the section header says "newest first", but the s98
    entries were appended at the END of the file, so 'first block' served a
    2026-08-13 entry as NEWEST for two days of sessions. That is worse than a
    missing entry: every session is told to orient on the ledger, and this is
    the ledger's own front page. Reading the DATE off each heading makes the
    pack right under either convention, and right again if the two ever mix.
    Falls back to the first block when no heading carries a parseable date.
    """
    m = re.search(r'^## 6\. Session log.*?$', worklog, re.M)
    if not m:
        return '(session-log section not found)'
    tail = worklog[m.end():]
    # '^## ' terminator: without it, any section appended AFTER the session
    # log would be swallowed into the "newest entry" and injected wholesale.
    blocks = re.findall(r'^### .*?(?=^### |^## |\Z)', tail, re.M | re.S)
    if not blocks:
        return '(no session entries yet)'
    dated = []
    for i, block in enumerate(blocks):
        heading = block.split('\n', 1)[0]
        if re.match(r'^###\s+\d{4}-\d{2}-\d{2}', heading):
            dated.append((heading_rank(heading[3:], i), block))
    if dated:
        return max(dated, key=lambda pair: pair[0])[1].strip()
    return blocks[0].strip()


def decisions_block():
    """The SETTLED + CONTESTED tables from docs/DECISIONS.md.

    NEVER trimmed. This block exists because settled answers were being
    re-asked (s94: the demo venue, already named in the demo script), and a
    register nobody loads is a register nobody consults. Extracts only the two
    tables - the file's own preamble and rules are for humans editing it.
    """
    if not os.path.exists(DECISIONS):
        return ('(docs/DECISIONS.md missing - every question to the user is '
                'unguarded; recreate it)')
    try:
        with open(DECISIONS, 'r', encoding='utf-8', errors='replace') as f:
            text = f.read()
    except Exception as e:
        return '(DECISIONS.md unreadable: %s)' % e
    out = []
    for head in ('## SETTLED', '## CONTESTED'):
        m = re.search(r'^%s.*?(?=^## |\Z)' % re.escape(head), text,
                      re.M | re.S)
        if m:
            out.append(m.group(0).strip())
    return '\n\n'.join(out) if out else '(no decision tables found)'


def run_git(args, timeout=15):
    try:
        r = subprocess.run(['git'] + args, cwd=ROOT, capture_output=True,
                           text=True, timeout=timeout)
        return r.stdout.strip()
    except Exception as e:
        return '(git failed: %s)' % e


def git_block():
    branch = run_git(['rev-parse', '--abbrev-ref', 'HEAD'])
    dirty = run_git(['status', '--porcelain'])
    n_dirty = len([l for l in dirty.splitlines() if l.strip()])
    log = run_git(['log', '--oneline', '-5'])
    return 'branch: %s | dirty files: %d\n%s' % (branch, n_dirty, log)


def gate_line():
    if not os.path.exists(PRESHIP):
        return '(no preship.py found)'
    try:
        r = subprocess.run([sys.executable, PRESHIP, '--fast'], cwd=ROOT,
                           capture_output=True, text=True,
                           timeout=PRESHIP_TIMEOUT)
        summary = ''
        for line in (r.stdout or '').splitlines():
            if line.startswith('== preship summary:'):
                summary = line
                break
        verdict = 'PASS' if r.returncode == 0 else 'FAIL'
        return ('%s (--fast) %s  [full preship still required before any '
                'commit/ship]' % (verdict, summary))
    except subprocess.TimeoutExpired:
        return 'preship --fast TIMED OUT after %ds - run it manually' \
               % PRESHIP_TIMEOUT
    except Exception as e:
        return '(preship failed to run: %s)' % e


def baselines_block():
    if not os.path.exists(AUDIT_CACHE):
        return ('(no audit cache - run `python scripts/audit.py` to '
                '(re)generate)')
    try:
        import json
        with open(AUDIT_CACHE, 'r', encoding='ascii') as f:
            data = json.load(f)
        keys = [k for k in data if not k.startswith('_')]
        return '\n'.join('%s: %s' % (k, data[k]) for k in keys)
    except Exception as e:
        return '(audit cache unreadable: %s)' % e


def assemble():
    worklog = read_worklog()
    parts = []
    parts.append('=== %s CONTEXT PACK (scripts/context_pack.py) ===' %
                 PROJECT_NAME)
    parts.append('Generated deterministically; re-injected at session '
                 'start/resume and after every compaction. Root: %s' % ROOT)
    if worklog is None:
        parts.append('DEGRADED: docs/WORKLOG.md not found - create it from '
                     'the template before working.')
        sec0, newest = '(no ledger)', '(no ledger)'
    else:
        sec0 = section_zero(worklog)
        newest = newest_entry(worklog)
        if len(newest) > NEWEST_MAX:
            newest = (newest[:NEWEST_MAX] +
                      '\n[... entry truncated at source - read it in full with '
                      "grep -n '^### ' docs/WORKLOG.md | head -1 ...]")
    parts.append('--- WORKING MODEL + SEAMS (WORKLOG.md section 0, '
                 'verbatim) ---\n' + sec0)
    parts.append('--- SETTLED DECISIONS (docs/DECISIONS.md) - CHECK BEFORE '
                 'ASKING THE USER ANYTHING ---\n' + decisions_block())
    parts.append('--- NEWEST SESSION-LOG ENTRY (WORKLOG.md section 6) ---\n'
                 + newest)
    parts.append('--- GIT ---\n' + git_block())
    parts.append('--- STATIC GATES ---\n' + gate_line())
    parts.append('--- BASELINES / AUDIT CACHE ---\n' + baselines_block())
    parts.append('--- STANDING REMINDERS ---\n' + REMINDERS.rstrip())
    pack = sanitize('\n\n'.join(parts))

    # Cap enforcement with an explicit trim priority: trim the newest entry
    # first (fully regenerable by reading the ledger), then section 0; never
    # trim git/gates/reminders. Victims are sanitized before replace so they
    # match their occurrence inside the already-sanitized pack.
    if len(pack) > MAX_CHARS:
        for victim in (sanitize(newest), sanitize(sec0)):
            overflow = len(pack) - MAX_CHARS
            if overflow <= 0:
                break
            keep = max(200, len(victim) - overflow - 60)
            if keep >= len(victim):
                continue   # victim too short to help - no-op trim would only
                           # ADD a spurious marker and grow the pack
            trimmed = victim[:keep] + '\n[... truncated to fit hook cap ...]'
            pack = pack.replace(victim, trimmed, 1)
        if len(pack) > MAX_CHARS:
            # Overflow originated outside the victims (e.g. a huge audit
            # cache). Hard-cap with a VISIBLE marker - never chop silently.
            pack = pack[:MAX_CHARS - 40] + '\n[... hard-capped at hook limit ...]'
    return pack


def main():
    try:
        print(assemble())
    except Exception as e:
        # Sanitize the exception text too - an unencodable char in an error
        # message must not crash the fallback and break the exit-0 contract.
        msg = ('=== CONTEXT PACK DEGRADED (%s) ===' % e)
        print(msg.encode('ascii', 'replace').decode('ascii'))
        print('Read docs/WORKLOG.md section 0 (working model) and the newest '
              'session-log entry manually before doing anything.')
    return 0   # a SessionStart hook must never block a session


if __name__ == '__main__':
    sys.exit(main())
