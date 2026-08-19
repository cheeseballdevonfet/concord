"""ask_check.py - refuse to send a client mail that re-asks a settled question.

WHY THIS EXISTS (2026-08-19, session 99). Four times we put a question to the
client that they had already answered. Not once was it carelessness in the
moment: their answers sit scattered across ~32 files in correspondence/, one of
them saved under a filename whose DATE contradicts the mail inside it, and
nothing ever collected them. Each check was done by hand, differently each
time, and only when someone thought to ask "are you sure?".

So the check stops being a habit and becomes a command. Every numbered ask in a
draft mail is scored against docs/CLIENT_ANSWER_INDEX.jsonl - one row per thing
the client has ever told us, with their words verbatim and the file:line they
said it at. Anything that looks answered is printed with the quote, and the
command exits non-zero.

WHAT IT IS NOT: it does not decide. It flags, quotes, and points at the source
line so a human re-reads it. A DEFERRED row ("management will confirm") is a
legitimate reason to ask again, and the tool says so rather than silencing it.

Usage:
    python scripts/ask_check.py correspondence/<mail>-DRAFT.md
    python scripts/ask_check.py <mail> --min-score 3   # stricter/looser
"""

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, 'docs', 'CLIENT_ANSWER_INDEX.jsonl')

# The mail body starts after this marker; everything above it is our own
# working notes and must never be scored (it QUOTES her answers, so scoring it
# would flag every ask against the very note explaining why it is being asked).
BODY_MARKER = '**Subject:**'

STOP = set('''a an and are as at be been but by can could do does for from had has have
how i if in into is it its of on or our she that the their them then there these they
this to was we were what when where which who will with would you your us do not
please could would should shall may might must one two three four five six seven
eight nine ten new old same also any all each per via yes no'''.split())


def tokens(text):
    """Lowercase word/number tokens, stopwords dropped, length>=3 kept."""
    raw = re.findall(r"[a-z0-9][a-z0-9/_-]*", text.lower())
    return [t for t in raw if len(t) >= 3 and t not in STOP]


def distinctive(tok):
    """A token specific enough that sharing it means something: policy numbers,
    GSTINs, long names. Generic words ('policy', 'grid') are not."""
    return any(ch.isdigit() for ch in tok) or len(tok) >= 8


def load_index(path):
    if not os.path.exists(path):
        sys.stderr.write(
            'ask_check: no answer index at %s\n'
            '  Build it first - it is mined from correspondence/ by the\n'
            '  mine-client-answer-index workflow. Without it this check is\n'
            '  blind, and a blind check is worse than none, so this is an\n'
            '  error rather than a pass.\n' % path)
        raise SystemExit(2)
    rows = []
    with open(path, encoding='utf-8') as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            try:
                rows.append(json.loads(line))
            except ValueError as exc:
                raise SystemExit('ask_check: %s line %d is not valid JSON: %s'
                                 % (path, n, exc))
    return rows


def extract_asks(mail_path):
    """The numbered asks in the mail BODY. Returns [(number, text)]."""
    with open(mail_path, encoding='utf-8') as fh:
        text = fh.read()
    if BODY_MARKER in text:
        text = text.split(BODY_MARKER, 1)[1]
    asks, current, num = [], [], None
    for line in text.splitlines():
        m = re.match(r'\*\*(\d+)\.', line.strip())
        if m:
            if num is not None:
                asks.append((num, ' '.join(current).strip()))
            num, current = int(m.group(1)), [line]
        elif num is not None:
            if line.strip().startswith('#') or line.strip().startswith('---'):
                asks.append((num, ' '.join(current).strip()))
                num, current = None, []
            else:
                current.append(line)
    if num is not None:
        asks.append((num, ' '.join(current).strip()))
    return asks


def score(ask_text, row):
    """How strongly this ask looks like this recorded answer.

    Distinctive tokens (policy numbers, long names) are worth 2; ordinary
    shared words 1. Scoring against the row's KEYWORDS plus its topic, never
    against the verbatim quote - the quote is the client's prose and matching
    it rewards shared English rather than shared subject.
    """
    a = set(tokens(ask_text))
    r = set(tokens(row.get('keywords', '') + ' ' + row.get('topic', '')))
    shared = a & r
    return sum(2 if distinctive(t) else 1 for t in shared), shared


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('mail', help='the draft mail to check')
    ap.add_argument('--index', default=INDEX)
    ap.add_argument('--min-score', type=int, default=6,
                    help='flag an ask at or above this score (default 6)')
    ap.add_argument('--top', type=int, default=3,
                    help='how many candidate answers to print per ask')
    args = ap.parse_args()

    rows = load_index(args.index)
    asks = extract_asks(args.mail)
    if not asks:
        sys.stderr.write('ask_check: found no numbered asks in %s - is the '
                         '"%s" body marker present?\n' % (args.mail, BODY_MARKER))
        raise SystemExit(2)

    print('ask_check: %d asks in %s vs %d recorded client answers'
          % (len(asks), os.path.basename(args.mail), len(rows)))
    print()

    flagged = []
    for num, text in asks:
        scored = []
        for row in rows:
            s, shared = score(text, row)
            if s >= args.min_score:
                scored.append((s, shared, row))
        scored.sort(key=lambda x: -x[0])
        if not scored:
            continue
        flagged.append(num)
        head = re.sub(r'\s+', ' ', text)[:88]
        print('  ASK %-3d %s' % (num, head))
        for s, shared, row in scored[:args.top]:
            note = {'FULL': 'ANSWERED - almost certainly a re-ask',
                    'PARTIAL': 'answered NARROWLY - check the remainder is what you ask',
                    'AMBIGUOUS': 'answered AMBIGUOUSLY - quote it back, do not re-ask',
                    'DEFERRED': 'they said they would come back - a chase is legitimate',
                    }.get(row.get('completeness'), row.get('completeness'))
            print('     [score %2d] %s' % (s, note))
            print('       %s said, %s (%s:%s):'
                  % (row.get('who'), row.get('date'), row.get('file'), row.get('line')))
            quote = re.sub(r'\s+', ' ', row.get('client_verbatim', ''))
            print('       "%s"' % (quote[:300] + ('...' if len(quote) > 300 else '')))
            if row.get('remainder'):
                print('       STILL OPEN: %s'
                      % re.sub(r'\s+', ' ', row['remainder'])[:220])
            print('       matched on: %s' % ' '.join(sorted(shared)[:12]))
        print()

    if flagged:
        print('ask_check: %d of %d asks look already answered: %s'
              % (len(flagged), len(asks), ', '.join(str(n) for n in flagged)))
        print('Open every file:line above and read it before sending. If an ask')
        print('survives that reading, say so in the draft and why - the point is')
        print('that it was checked, not that it was silenced.')
        return 1

    print('ask_check: no ask matched a recorded answer at score >= %d.'
          % args.min_score)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
