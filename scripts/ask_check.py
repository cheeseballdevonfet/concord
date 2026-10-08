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

THE FILE-FAULT TRIPWIRE (2026-10-08, FAILURE_MODES WR-3). The client was
told a statement "has no column headings" and asked to send it again. The
headings were on its fourth row, under a summary; the claim came from
reading the top rows. So a line of the message that calls one of THEIR
files wrong (no headings, blank, cannot be read, wrong sheet, a missing
column) is refused unless the draft carries, on one line,

    FILE-CHECK: <path from the repo root> md5=<the file's md5>

and this command then opens that file itself and prints the SHAPE of its
first rows - how many cells each holds and how many are text - never a
cell's value (a client file carries bank details and PANs). A "no headings"
line is refused outright while the file has a row that reads as headings
(all text, figures starting under it), unless the stamp ends
"not-headings=<row>[,<row>]" naming each such row as read and not headings.

Usage:
    python scripts/ask_check.py correspondence/<mail>-DRAFT.md
    python scripts/ask_check.py <mail> --min-score 3   # stricter/looser
"""

import argparse
import hashlib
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


# ---------------------------------------------------------------------------
# The file-fault tripwire (module docstring; FAILURE_MODES WR-3)
# ---------------------------------------------------------------------------

# A WhatsApp draft has no Subject line; its message starts under this heading.
MESSAGE_MARKER = '## The message'

# Words that call a file's own make-up wrong. Deliberately not "send it
# again": that is also said of a file that never arrived, which has no bytes
# to check.
FILE_FAULT = re.compile(r"""(?ix) \b (?:
      no \s+ (?:column \s+ | row \s+)? head(?:ing|er)s?
    | without \s+ (?:column \s+)? head(?:ing|er)s?
    | head(?:ing|er)s? \s+ (?:is|are) \s+ missing
    | with \s+ the \s+ head(?:ing|er)s?
    | (?:is|are|looks|came) \s+ (?:blank|empty|corrupt\w*)
    | cannot \s+ (?:be \s+)? (?:open(?:ed)?|read)
    | wrong \s+ (?:file|sheet)
    | (?:sheet|column|tab) \s+ is \s+ missing
    | missing \s+ (?:sheet|column|tab)s?
    ) \b""")
HEADING_CLAIM = re.compile(r'(?i)head(?:ing|er)s?')
FILE_CHECK = re.compile(
    r'(?m)^>?\s*FILE-CHECK:\s*(.+?)\s+md5=([0-9a-fA-F]{32})'
    r'(?:\s+not-headings=([0-9, ]+))?\s*$')

PROBE_ROWS = 40          # rows read from the top of each sheet
HEADING_MIN_CELLS = 4    # fewer filled cells than this is a title, not headings
SHAPE_ROWS_PRINTED = 12


def message_lines(text):
    """The lines the client will read: the body, without our own quoted
    notes and headings."""
    for marker in (BODY_MARKER, MESSAGE_MARKER):
        if marker in text:
            text = text.split(marker, 1)[1]
            break
    lines = [ln.strip() for ln in text.splitlines()]
    return [ln for ln in lines if ln and not ln.startswith(('>', '#'))]


def file_faults(text):
    """The message lines that call a client file wrong."""
    return [ln for ln in message_lines(text) if FILE_FAULT.search(ln)]


def file_checks(text):
    """Every FILE-CHECK stamp in the draft: [(path, md5, rows read and
    found not to be headings)]."""
    out = []
    for m in FILE_CHECK.finditer(text):
        cleared = {int(n) for n in re.findall(r'\d+', m.group(3) or '')}
        out.append((m.group(1).strip().strip('`'), m.group(2).lower(), cleared))
    return out


def _is_text(value):
    """A cell that holds words - not a number, a date, or a number typed as
    text."""
    if not isinstance(value, str):
        return False
    try:
        float(value.replace(',', '').replace('%', '').strip())
    except ValueError:
        return True
    return False


def _rows(path):
    """{sheet: [row values]} for the top of a file, or None when this
    command cannot read the type."""
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.xlsx', '.xlsm'):
        try:
            import openpyxl
        except ImportError:
            raise SystemExit('ask_check: openpyxl is needed to open %s - run '
                             'this with the project venv python.' % path)
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            return {ws.title: [list(row) for _, row in zip(
                range(PROBE_ROWS), ws.iter_rows(values_only=True))]
                for ws in book.worksheets}
        finally:
            book.close()
    if ext == '.csv':
        import csv
        with open(path, newline='', encoding='utf-8', errors='replace') as fh:
            return {'(csv)': [row for _, row in zip(range(PROBE_ROWS),
                                                    csv.reader(fh))]}
    return None


def probe(path):
    """The shape of the top of every sheet: {sheet: [(row number, filled
    cells, text cells, reads as headings)]}. Counts only - a value never
    leaves this function. A row reads as headings when it is all text, at
    least HEADING_MIN_CELLS wide, and the next filled row carries a figure.
    """
    sheets = _rows(path)
    if sheets is None:
        return None
    shape = {}
    for name, rows in sheets.items():
        counted = []
        for number, row in enumerate(rows, 1):
            filled = [v for v in row if v is not None and str(v).strip()]
            if filled:
                counted.append((number, len(filled),
                                sum(1 for v in filled if _is_text(v))))
        shape[name] = [
            (number, filled, text,
             filled >= HEADING_MIN_CELLS and text == filled
             and i + 1 < len(counted)
             and counted[i + 1][2] < counted[i + 1][1])
            for i, (number, filled, text) in enumerate(counted)]
    return shape


def _md5(path):
    digest = hashlib.md5()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def check_file_faults(text, root=ROOT):
    """Problems found with what the message says about a client file (0 is
    a pass). Prints each one, and the shape of every stamped file."""
    faults = file_faults(text)
    if not faults:
        return 0
    print('ask_check: %d line(s) of the message call a client file wrong:'
          % len(faults))
    for line in faults:
        print('    %s' % line[:110])
    stamps = file_checks(text)
    if not stamps:
        print('  NO FILE-CHECK STAMP. Add, on one line of the draft notes:')
        print('    FILE-CHECK: <path from the repo root> md5=<its md5>')
        print('  and run this again - it opens the file and prints the shape')
        print('  of its rows. The file is checked first; then the line goes.')
        return 1
    claims_headings = [ln for ln in faults if HEADING_CLAIM.search(ln)]
    problems = 0
    for rel, want, cleared in stamps:
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            print('  FILE-CHECK %s: no such file.' % rel)
            problems += 1
            continue
        got = _md5(path)
        if got != want:
            print('  FILE-CHECK %s: md5 is %s, the stamp says %s - the stamp '
                  'is for other bytes.' % (rel, got, want))
            problems += 1
            continue
        shape = probe(path)
        if shape is None:
            print('  FILE-CHECK %s: md5 ok. This type cannot be opened here '
                  '- read every row or page of it yourself.' % rel)
            continue
        print('  FILE-CHECK %s: md5 ok. Top %d rows, counts only:'
              % (rel, PROBE_ROWS))
        for sheet, rows in shape.items():
            print('    sheet "%s"' % sheet)
            shown = rows[:SHAPE_ROWS_PRINTED] + [
                r for r in rows[SHAPE_ROWS_PRINTED:] if r[3]]
            for number, filled, text, heading in shown:
                print('      row %3d: %3d filled, %3d text%s' % (
                    number, filled, text,
                    '   <- reads as a HEADING row' if heading else ''))
            unread = [r[0] for r in rows if r[3] and r[0] not in cleared]
            if claims_headings and unread:
                many = len(unread) > 1
                print('    REFUSED: the message says there are no headings, '
                      'and row%s %s of "%s" read%s as headings.' % (
                          's' if many else '',
                          ' and '.join(str(n) for n in unread), sheet,
                          '' if many else 's'))
                print('    Open %s. If %s not headings, end the stamp with '
                      'not-headings=%s and say why in the notes.' % (
                          'them' if many else 'that row',
                          'they are' if many else 'it is',
                          ','.join(str(n) for n in unread)))
                problems += 1
    return problems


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

    with open(args.mail, encoding='utf-8') as fh:
        file_problems = check_file_faults(fh.read())
    if file_problems:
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
    if file_problems:
        print('ask_check: NOT CLEAR TO SEND - %d problem(s) with what the '
              'message says about a client file (above).' % file_problems)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
