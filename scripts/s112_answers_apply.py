r"""s112 ANSWERS APPLY - three of Pooja's 2026-10-05 answers that live as
versioned, audited DATA (never code). Tanish's GO: chat, 2026-10-05.

SEAM (a) + (c). Writes NOTHING without --apply; the dry run does every
write inside a transaction, shows before / after, and rolls back.

WHAT IS APPLIED, AND WHO DECIDED IT
(`correspondence/2026-10-05-pooja-answers-RAW.md`):

  [1] D-73 - the two SME lines, as declared in grid_name_maps
      (_SME_S112_SUB_LINE), added to every live `sme_sub_line_map` table
      (April, May-June, July) through grid_membership.add_alias:
        Tata AIG  + 'Workman Insurance' -> LIABILITY_ALL   ("correct")
        ICICI     + 'Group Mediclaim'   -> GMC_GPA_GTLI    ("yes Tata AIG
                                           and HDFC were exceptions.")
  [2] D-72 - ReconConfig PREMIUM_TOLERANCE = 1.00, effective 2026-07-01
      ("allow upto 1 rupee.") through recon_config.append_config.
  [3] D-76 - the Tata AIG statement layout's posting column
      (`sap_doc_posting_no`), so one policy's weekly and monthly commission
      lines are summed ("Consider it received.") through recon.save_mapping.

WHAT IT DOES NOT DO: it re-prices nothing and reconciles nothing. Those
are the next two acts, each with its own proof:
    scripts\reprice_against_sheet.py --cycle 2026-07   (the two SME records)
    scripts\recon_cycle_run.py --rerun                 (tolerance + Tata)

IDEMPOTENT: a pair already present, a tolerance row already 1.00 at that
month, a mapping already declaring the column - each is reported and
skipped. REFUSED (rolled back, exit 1): a tolerance row at that month with
a DIFFERENT value; a Tata mapping declaring a DIFFERENT posting column; a
pair the membership service refuses.

USAGE:
    .venv\Scripts\python scripts\s112_answers_apply.py                # dry
    .venv\Scripts\python scripts\s112_answers_apply.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_answers_apply.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import os
import sys
import traceback
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's112-answers-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import (db_target, grid_membership, grid_name_maps,  # noqa: E402
                  models, recon, recon_config, recon_statement_maps)

SME = models.ProductLine.SME
TABLE = 'sme_sub_line_map'
NOTE = ('s112: Pooja 2026-10-05 answers (D-72, D-73, D-76); Tanish GO the '
        'same day.')
TOLERANCE = Decimal('1.00')
TOLERANCE_MONTH = date(2026, 7, 1)
TATA_ROW = 'RECON-1 TATA_AIG'
PAIRS = [p for p in grid_name_maps.PAIRS
         if p.product == SME and p.table == TABLE
         and (p.source_key, p.member_value,
              p.match_attrs.get('type_of_policy')) in (
             ('Tata AIG General Insurance Company Limited',
              'LIABILITY_ALL', 'Workman Insurance'),
             ('ICICI Lombard General Insurance Company Limited',
              'GMC_GPA_GTLI', 'Group Mediclaim'))]


class _Rollback(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def step_pairs(actor):
    """[1] the two declared pairs onto every live sub-line table."""
    say('')
    say('[1] SME sub-line pairs (D-73)')
    if len(PAIRS) != 2:
        raise SystemExit('expected the 2 declared D-73 pairs, found %d - '
                         'refusing.' % len(PAIRS))
    tables = list(models.MembershipTable.objects
                  .filter(product=SME, name=TABLE, is_archived=False)
                  .order_by('effective_month'))
    if not tables:
        raise SystemExit('no live %s table - refusing.' % TABLE)
    added = 0
    for table in tables:
        for pair in PAIRS:
            result = grid_membership.add_alias(
                SME, TABLE, pair.source_key, pair.member_value,
                as_of=table.effective_month, actor=actor, note=NOTE,
                match_attrs=dict(pair.match_attrs))
            if result.table.pk != table.pk:
                raise SystemExit(
                    'the in-force table for %s is %s, not %s - refusing.'
                    % (table.effective_month, result.table.pk, table.pk))
            added += int(result.created)
            say('    %s  table %d (%s): %s + %s -> %s'
                % ('ADDED          ' if result.created else
                   'already present',
                   table.pk, table.effective_month, pair.source_key[:22],
                   pair.match_attrs.get('type_of_policy'),
                   pair.member_value))
    return added


def step_tolerance(actor):
    """[2] the premium-match tolerance."""
    say('')
    say('[2] Reconciliation premium tolerance (D-72)')
    K = models.ReconConfigKey.PREMIUM_TOLERANCE
    before = recon_config.premium_tolerance(TOLERANCE_MONTH)
    exact = (models.ReconConfig.objects
             .filter(key=K, effective_month=TOLERANCE_MONTH,
                     is_archived=False).order_by('-id').first())
    say('    in force for %s before: %s' % (TOLERANCE_MONTH, before))
    if exact is not None and exact.value == TOLERANCE:
        say('    already applied (row %d)' % exact.pk)
        return 0
    if exact is not None:
        say('    *** REFUSED: a row at %s already holds %s, not %s - a '
            'threshold change is its own decision.'
            % (TOLERANCE_MONTH, exact.value, TOLERANCE))
        return -1
    row = recon_config.append_config(
        K, TOLERANCE, TOLERANCE_MONTH, actor=actor,
        note='D-72: Pooja 2026-10-05 "allow upto 1 rupee." s112.')
    say('    APPENDED %s = %s effective %s (row %d); in force now: %s'
        % (K, TOLERANCE, TOLERANCE_MONTH, row.pk,
           recon_config.premium_tolerance(TOLERANCE_MONTH)))
    return 1


def step_tata(actor):
    """[3] the Tata AIG layout's posting column."""
    say('')
    say('[3] Tata AIG statement layout - posting column (D-76)')
    want = recon_statement_maps.STATEMENT_LAYOUTS['TATA_AIG'][
        'posting_ref_column']
    row = models.MisColumnMapping.objects.filter(
        name=TATA_ROW, is_active=True).first()
    if row is None:
        raise SystemExit('no active mapping row %r - refusing.' % TATA_ROW)
    have = (row.posting_ref_column or '').strip()
    say('    row %d declares: %r' % (row.pk, have))
    if have == want:
        say('    already applied')
        return 0
    if have:
        say('    *** REFUSED: the row declares %r, not %r - investigate, '
            'never overwrite silently.' % (have, want))
        return -1
    recon.save_mapping(actor, {'posting_ref_column': want}, instance=row)
    say('    SET posting_ref_column = %r (audited mis_mapping_changed)'
        % want)
    return 1


def main():
    ap = argparse.ArgumentParser(description='s112 answers apply')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 ANSWERS APPLY: %s' % ('APPLY - this WRITES' if opts.apply
                                     else 'DRY RUN - nothing is kept'))
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            raise SystemExit('No user %r on this instance.' % opts.actor)
    if opts.apply and actor is None:
        raise SystemExit('REFUSED: --apply needs --actor.')

    try:
        with transaction.atomic():
            a = step_pairs(actor)
            b = step_tolerance(actor)
            c = step_tata(actor)
            if b < 0 or c < 0:
                transaction.set_rollback(True)
                say('')
                say('*** REFUSAL(S) - rolled back, nothing kept. ***')
                return 1
            say('')
            say('SUMMARY: %d pair entr%s added, tolerance %s, Tata column %s'
                % (a, 'y' if a == 1 else 'ies',
                   'appended' if b else 'already 1.00',
                   'set' if c else 'already set'))
            if not opts.apply:
                raise _Rollback()
    except _Rollback:
        say('')
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        return 1
    say('')
    say('APPLIED. Next, in order: reprice_against_sheet.py --cycle 2026-07, '
        'then recon_cycle_run.py --rerun.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
