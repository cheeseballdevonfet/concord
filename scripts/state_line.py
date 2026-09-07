#!/usr/bin/env python
"""state_line.py - one-line live-state banner, injected on EVERY user prompt.

Wired as a Claude Code UserPromptSubmit hook (see claude-config/settings.json).
On exit 0, stdout is added as model-visible context ahead of the prompt.

WHY IT EXISTS: the SessionStart pack is a snapshot refreshed only on
startup/resume/compact. A session that commits mid-chat can then answer
"where are we" questions from stale state (a real incident in the source
project: completed steps were restated as pending). This line carries the
CURRENT HEAD, newest ledger entry, and tree state on every single prompt -
the mid-session drift guard.

CONTRACTS (keep these - they are safety-critical for the hook):
- ALWAYS exit 0, and on ANY internal error print NOTHING. In the
  UserPromptSubmit hook contract a non-zero exit can erase the user's
  prompt; the guard must never break a turn.
- Build the entire line BEFORE a single print() call, so partial output is
  impossible.
- Short per-git-call timeouts (it runs on every prompt).
- ASCII-sanitized output.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKLOG = os.path.join(ROOT, 'docs', 'WORKLOG.md')
GIT_TIMEOUT = 10


def run_git(args):
    r = subprocess.run(['git'] + args, cwd=ROOT, capture_output=True,
                       text=True, timeout=GIT_TIMEOUT)
    return r.stdout.strip()


def deploy_drift():
    """How many local commits are NOT on origin/main - built but NOT DEPLOYED.

    WHY THIS IS ON THE PROMPT LINE. Render deploys from origin/main, so a
    commit that is not pushed is not live, however green its gates were.
    Tanish caught me on 2026-08-15 writing "checked on hosted" about a run
    that used LOCAL code against the hosted DATABASE while origin/main was
    FIVE commits behind. The word "hosted" had been carrying two different
    meanings - the database my scripts connect to directly, and the
    deployment only a push updates - and nothing on screen distinguished
    them. Now the gap is stated on every single prompt, so neither of us can
    report it from memory.

    NO NETWORK CALL: this reads the local ref only (fetching on every prompt
    would be slow and could hang, and this hook must never delay a turn). It
    is therefore exact for commits made on THIS machine, and can lag if
    someone pushed from somewhere else.
    """
    for ref in ('@{upstream}', 'origin/main'):
        out = run_git(['rev-list', '--count', '%s..HEAD' % ref])
        if out.isdigit():
            return 'pushed' if out == '0' else 'UNPUSHED(%s)' % out
    return 'no-upstream'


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


def newest_heading():
    if not os.path.exists(WORKLOG):
        return '(no WORKLOG.md)'
    with open(WORKLOG, 'r', encoding='utf-8', errors='replace') as f:
        text = f.read()
    m = re.search(r'^## 6\. Session log.*?$', text, re.M)
    if not m:
        return '(session-log section not found)'
    # By what the heading SAYS - date, session, follow-on - not by position:
    # the s98 entries were appended at the END while this read the first
    # heading (a two-day-old entry as the ledger head), and then a same-date
    # tie by file order served follow-on 36 under a newest-first section.
    # Same helper shape as context_pack.newest_entry; a test pins the two
    # against each other.
    heads = re.findall(r'^### (.+)$', text[m.end():], re.M)
    if not heads:
        return '(no entries yet)'
    dated = [(heading_rank(h, i), h) for i, h in enumerate(heads)
             if re.match(r'\s*(\d{4}-\d{2}-\d{2})', h)]
    if not dated:
        return heads[0].strip()
    return max(dated, key=lambda pair: pair[0])[1].strip()


def main():
    try:
        head = run_git(['log', '-1', '--oneline'])
        dirty = [l for l in run_git(['status', '--porcelain']).splitlines()
                 if l.strip()]
        tree = 'clean' if not dirty else 'dirty(%d)' % len(dirty)
        line = '[state] HEAD: %s | ledger: %s | tree: %s | deploy: %s' % (
            head, newest_heading(), tree, deploy_drift())
        print(line.encode('ascii', 'replace').decode('ascii'))
    except Exception:
        pass   # print nothing on error - never risk eating the prompt
    return 0


if __name__ == '__main__':
    sys.exit(main())
