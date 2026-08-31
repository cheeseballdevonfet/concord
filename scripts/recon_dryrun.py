"""RECON-1 stage 1 - run the ZERO-WRITE reconciliation dry run on the real
insurer statements and print the report.

Reads `client_data/reincomingcommissionconcord/` (protected drop, opened
READ-ONLY) and the local database (READS ONLY - the run is wrapped in a
force-rolled-back transaction and asserts its own table counts). Refuses any
drop file that is neither declared in recon_statement_maps.FILE_LAYOUTS nor
recorded as a REFUSED_FILES decision - a new statement must be declared,
never guessed.

USAGE:
    .venv\\Scripts\\python scripts\\recon_dryrun.py              # July cycle
    .venv\\Scripts\\python scripts\\recon_dryrun.py --cycle 2026-07
"""
import argparse
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

import django                                              # noqa: E402
django.setup()

from core import recon_dryrun, recon_statement_maps       # noqa: E402

DROP = os.path.join(ROOT, 'client_data', 'reincomingcommissionconcord')


def parse_cycle(text):
    year, month = text.split('-')
    return date(int(year), int(month), 1)


def kv(d, indent='      '):
    return '\n'.join('%s%s: %s' % (indent, k, v)
                     for k, v in sorted(d.items(), key=lambda x: str(x[0])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cycle', default='2026-07',
                    help='payout cycle, YYYY-MM (default 2026-07)')
    args = ap.parse_args()
    cycle = parse_cycle(args.cycle)

    on_disk = sorted(os.listdir(DROP))
    declared = set(recon_statement_maps.FILE_LAYOUTS)
    refused = set(recon_statement_maps.REFUSED_FILES)
    undeclared = [f for f in on_disk if f not in declared | refused]
    missing = sorted((declared | refused) - set(on_disk))
    if undeclared:
        print('REFUSING: %d file(s) on disk have no declared layout and no '
              'recorded refusal decision:' % len(undeclared))
        for f in undeclared:
            print('  %s' % f)
        print('Declare each in recon_statement_maps (or record the refusal '
              'decision) and re-run. Guessing a layout is not an option.')
        return 2
    if missing:
        print('REFUSING: %d declared file(s) are NOT on disk. The drop is a '
              'protected tree - a declared file vanishing is census drift '
              'that must be explained, not warned past:' % len(missing))
        for f in missing:
            print('  %s' % f)
        return 2

    sources = []
    for fname in on_disk:
        if fname in refused:
            continue
        with open(os.path.join(DROP, fname), 'rb') as fh:
            data = fh.read()
        layout_name = recon_statement_maps.FILE_LAYOUTS[fname]
        sources.append({
            'filename': fname, 'data': data,
            'layout': recon_statement_maps.STATEMENT_LAYOUTS[layout_name],
            'layout_name': layout_name,
        })

    report = recon_dryrun.dry_run(cycle, sources)

    print('== RECON-1 STAGE-1 DRY RUN (zero writes) ==')
    print('cycle: %s | premium tolerance: %s'
          % (report['cycle_month'], report['premium_tolerance']))
    print('reconcilable scope: %d record(s)' % report['scope_records'])
    print(kv(report['scope_by_insurer'], indent='  '))
    print('\n-- refused by decision (%d) --' % len(refused))
    for f in sorted(refused):
        print('  %s\n      %s' % (f, recon_statement_maps.REFUSED_FILES[f]))

    for src, entry in zip(sources, report['files']):
        print('\n-- %s [%s] --' % (entry['filename'], src['layout_name']))
        print('  insurer: %s%s' % (
            entry['declared_insurer'],
            '' if entry['insurer_in_master']
            else '  ** NO MASTER ROW - every row will surface unresolved **'))
        if entry['parse'] != 'ok':
            print('  PARSE REFUSED: %s' % entry['refusal'])
            continue
        print('  rows parsed: %d | column presence: %s'
              % (entry['rows_parsed'], entry['column_presence']))
        print('  row status: %s' % entry['row_status'])
        if entry['error_reasons']:
            print('  error reasons:\n%s' % kv(entry['error_reasons']))
        print('  MIS-row fate: %s' % entry['mis_row_fate'])
        if entry['in_book_not_reconcilable_detail']:
            print('  in-book-not-reconcilable detail (cycle status):\n%s'
                  % kv(entry['in_book_not_reconcilable_detail']))
        if 'record_verdicts' in entry:
            print('  record verdicts (%d in-scope for this insurer): %s'
                  % (entry['insurer_scope_records'],
                     entry['record_verdicts']))
            print('  verdict flags: %s' % entry['verdict_flags'])
            print('  premium variance: %s' % entry['premium_variance'])

    print('\n== COMBINED (all statements as one MIS universe vs the full '
          'scope) ==')
    c = report['combined']
    print('  record verdicts: %s' % c['record_verdicts'])
    print('  verdict flags: %s' % c['verdict_flags'])
    print('  premium variance: %s' % c['premium_variance'])
    print('  scope records whose insurer sent NO statement:\n%s'
          % kv(c['scope_records_with_no_statement_for_their_insurer'],
               indent='    '))

    wc = report['writes_check']
    print('\n== ZERO-WRITE CHECK: %s =='
          % ('CLEAN - no table count moved' if wc['clean'] else 'DIRTY'))
    for name in sorted(wc['before']):
        b, a = wc['before'][name], wc['after'][name]
        marker = '' if b == a else '   <-- MOVED'
        print('  %-22s %6d -> %6d%s' % (name, b, a, marker))
    return 0


if __name__ == '__main__':
    sys.exit(main())
