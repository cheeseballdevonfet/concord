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


def newest_heading():
    if not os.path.exists(WORKLOG):
        return '(no WORKLOG.md)'
    with open(WORKLOG, 'r', encoding='utf-8', errors='replace') as f:
        text = f.read()
    m = re.search(r'^## 6\. Session log.*?$', text, re.M)
    if not m:
        return '(session-log section not found)'
    e = re.search(r'^### (.+)$', text[m.end():], re.M)
    return e.group(1).strip() if e else '(no entries yet)'


def main():
    try:
        head = run_git(['log', '-1', '--oneline'])
        dirty = [l for l in run_git(['status', '--porcelain']).splitlines()
                 if l.strip()]
        tree = 'clean' if not dirty else 'dirty(%d)' % len(dirty)
        line = '[state] HEAD: %s | ledger: %s | tree: %s' % (
            head, newest_heading(), tree)
        print(line.encode('ascii', 'replace').decode('ascii'))
    except Exception:
        pass   # print nothing on error - never risk eating the prompt
    return 0


if __name__ == '__main__':
    sys.exit(main())
