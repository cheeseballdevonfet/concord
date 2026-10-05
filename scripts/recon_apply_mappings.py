"""RECON-1 stage 2 - write the DECLARED statement layouts as audited
MisColumnMapping rows (dry-run unless --apply).

The declarations live in backend/core/recon_statement_maps.py (the single
source, measured against the real files in stage 1). This script makes them
OPERATOR-VISIBLE data: one MisColumnMapping row per layout, written through
recon.save_mapping so every row carries its AuditLog history. Idempotent: an
existing row that already matches its declaration is a stated no-op; one
that DIFFERS refuses loudly (investigate - the row may carry an operator
edit this script must not silently overwrite).

THE RELIANCE GATE: the 'RELIANCE' layout pins IndusInd General Insurance
(measured s107: all 6 of the book's IndusInd policies appear in the
"reliance july" file - the client's own filing). That equivalence still
needs Tanish's explicit one-line confirm before it becomes a live mapping,
so this script SKIPS it unless --include-reliance-as-indusind is passed.

USAGE:
    .venv\\Scripts\\python scripts\\recon_apply_mappings.py                # dry run
    .venv\\Scripts\\python scripts\\recon_apply_mappings.py --apply --actor admin
    .venv\\Scripts\\python scripts\\recon_apply_mappings.py --apply --actor admin --include-reliance-as-indusind
Hosted: set DATABASE_URL (and a throwaway CONCORD_SECRET_KEY) first.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'recon-mappings-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.contrib.auth import get_user_model             # noqa: E402

from core import models, recon, recon_statement_maps      # noqa: E402

GATED_LAYOUT = 'RELIANCE'


def row_matches(row, mapping):
    return (row.insurer_id == mapping.insurer_id
            and row.column_map == mapping.column_map
            and row.sheet_name == mapping.sheet_name
            and row.header_row_index == mapping.header_row_index
            and (row.policy_no_prefix or '') == (mapping.policy_no_prefix or '')
            and (row.policy_no_suffix or '') == (mapping.policy_no_suffix or '')
            and _patterns(row) == _patterns(mapping)
            and row.is_active)


def _patterns(m):
    # The DECLARED matching rule of a layout: the two policy-number patterns
    # (RECON-MATCH-1) and the posting column (RECON-POSTINGS-1). The one set
    # of fields --update-match-rules may write.
    return ((m.policy_no_book_pattern or ''),
            (m.policy_no_statement_pattern or ''),
            (getattr(m, 'posting_ref_column', '') or ''))


def differs_only_in_match_rule(row, mapping):
    """RECON-MATCH-1: the row equals its declaration on every field except
    the two policy-number match patterns - the ONE difference
    --update-match-rules may write (audited). Any other difference still
    refuses: it may be an operator edit."""
    return (row.insurer_id == mapping.insurer_id
            and row.column_map == mapping.column_map
            and row.sheet_name == mapping.sheet_name
            and row.header_row_index == mapping.header_row_index
            and (row.policy_no_prefix or '') == (mapping.policy_no_prefix or '')
            and (row.policy_no_suffix or '') == (mapping.policy_no_suffix or '')
            and row.is_active
            and _patterns(row) != _patterns(mapping))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true',
                    help='write (default: dry-run, nothing written)')
    ap.add_argument('--actor', default='',
                    help='username for the audit rows (required with '
                         '--apply)')
    ap.add_argument('--update-match-rules', action='store_true',
                    help='write the declared policy-number match patterns '
                         'onto an existing row that differs ONLY in them '
                         '(RECON-MATCH-1)')
    ap.add_argument('--include-reliance-as-indusind', action='store_true',
                    help='also write the RELIANCE layout (pins IndusInd; '
                         'needs the recorded go)')
    args = ap.parse_args()

    actor = None
    if args.apply:
        if not args.actor:
            print('REFUSING: --apply needs --actor <username> for the '
                  'audit rows.')
            return 2
        actor = get_user_model().objects.filter(
            username=args.actor).first()
        if actor is None:
            print('REFUSING: no user %r on this database.' % args.actor)
            return 2

    verb = 'APPLY' if args.apply else 'DRY-RUN'
    print('== recon_apply_mappings (%s) ==' % verb)
    created = noop = updated = 0
    problems = []
    for layout_name in sorted(recon_statement_maps.STATEMENT_LAYOUTS):
        mapping, insurer = recon_statement_maps.build_mapping(layout_name)
        label = mapping.name
        if layout_name == GATED_LAYOUT and not args.include_reliance_as_indusind:
            print('  GATED   %-28s pins %r - held for the explicit go '
                  '(--include-reliance-as-indusind)'
                  % (label, recon_statement_maps.STATEMENT_LAYOUTS[
                      layout_name]['insurer']))
            continue
        if insurer is None:
            problems.append('%s: pinned insurer %r not in the master'
                            % (label, recon_statement_maps.STATEMENT_LAYOUTS[
                                layout_name]['insurer']))
            print('  REFUSED %-28s pinned insurer missing from master'
                  % label)
            continue
        existing = models.MisColumnMapping.objects.filter(name=label).first()
        if existing is not None:
            if row_matches(existing, mapping):
                noop += 1
                print('  NO-OP   %-28s already matches the declaration'
                      % label)
            elif (args.update_match_rules
                  and differs_only_in_match_rule(existing, mapping)):
                if args.apply:
                    recon.save_mapping(actor, {
                        'policy_no_book_pattern':
                            mapping.policy_no_book_pattern,
                        'policy_no_statement_pattern':
                            mapping.policy_no_statement_pattern,
                        'posting_ref_column': mapping.posting_ref_column,
                    }, instance=existing)
                updated += 1
                print('  %s %s match rule book=%r statement=%r'
                      % ('UPDATED' if args.apply else 'WOULD UPDATE', label,
                         mapping.policy_no_book_pattern,
                         mapping.policy_no_statement_pattern))
            else:
                problems.append('%s: EXISTS but differs from the '
                                'declaration - investigate, never '
                                'overwrite silently' % label)
                print('  REFUSED %-28s exists but DIFFERS' % label)
            continue
        if args.apply:
            recon.save_mapping(actor, {
                'name': label, 'insurer': insurer,
                'column_map': mapping.column_map,
                'sheet_name': mapping.sheet_name,
                'header_row_index': mapping.header_row_index,
                'policy_no_prefix': mapping.policy_no_prefix,
                'policy_no_suffix': mapping.policy_no_suffix,
                'policy_no_book_pattern': mapping.policy_no_book_pattern,
                'policy_no_statement_pattern':
                    mapping.policy_no_statement_pattern,
                'posting_ref_column': mapping.posting_ref_column,
                'is_active': True,
            })
            created += 1
            print('  CREATED %-28s -> %s' % (label,
                                             insurer.canonical_name))
        else:
            print('  WOULD CREATE %-23s -> %s' % (label,
                                                  insurer.canonical_name))
            created += 1

    print('== %s: %d %s, %d match rule(s) %s, %d no-op, %d problem(s); %d '
          'row(s) now on this database ==' % (
              verb, created, 'created' if args.apply else 'would create',
              updated, 'updated' if args.apply else 'would update',
              noop, len(problems),
                           models.MisColumnMapping.objects.count()))
    for p in problems:
        print('  PROBLEM: %s' % p)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
