r"""s109 APRIL GRID - load the April book's travel, life and SME blocks as
the 2026-04-01 TYPE_1 versions, activate them, and give the one partner
with April business its April slab.

SEAM (a)+(c): an ACTIVE grid version is blessed rate data; the slab
assignment selects which grid a policy reads. Writes NOTHING without
--apply: the whole act runs inside ONE transaction and rolls back at the
end of a dry run, so the counts you read are the counts the apply produces.

WHAT IS BEING APPLIED, AND WHO DECIDED IT. Pooja, 2026-09-09 item 4,
verbatim "April Alone" (D-64), on "does the AMJ book govern April alone, or
May too?"; with D-43 (a policy takes its own month's grid) April is a third
version month. Her 03-Sep "at that time we had only regular partners(70%)
grid" is why ONE April book loads, as TYPE_1, and why the April slab is
TYPE_1. The spec is grid_parse_specs.BOOK_70_APRIL (md5-pinned to the AMJ
file she attached 03-Sep); travel, life and SME parse through the SAME
block builders as July and May-June and are cell-identical to the May-June
70% book (a test parses both files and compares); health and motor are
ENUMERATED, never parsed - no April policy of either line exists, and one
would HOLD for want of a version.

WHAT IT PREDICTS, AND REFUSES OTHERWISE: exactly THREE new versions
(TRAVEL 1 cell, LIFE 216, SME 36), all TYPE_1 @ 2026-04-01, DRAFT then
ACTIVE; no version of any other month touched; exactly ONE slab
assignment (Param Investopedia Private Limited, TYPE_1, effective
2026-04-01 - the only partner with an April-dated policy on the July
cycle); no commission record moved (the re-price is the separate belted
act, on purpose - two decisions, two audit trails).

USAGE:
    .venv\Scripts\python scripts\s109_april_grid.py                    # dry run
    .venv\Scripts\python scripts\s109_april_grid.py --apply --actor admin
    .venv\Scripts\python scripts\s109_april_grid.py --sandbox <copy.sqlite3> --actor admin --apply
    .\scripts\hosted_apply.ps1 -Act s109_april_grid.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import os
import sys
import traceback
from datetime import date
from pathlib import Path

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
    os.environ['CONCORD_SECRET_KEY'] = 's109-april-throwaway'

import django                                              # noqa: E402
django.setup()

import io                                                  # noqa: E402

from django.core.management import call_command            # noqa: E402
from django.db import transaction                          # noqa: E402
from core import (db_target, grid_loader, grid_membership,  # noqa: E402
                  grid_parse_specs, models, partner_slabs)
from core.management.commands.grid_load_books import (  # noqa: E402
    blocking_version_for)

APRIL = date(2026, 4, 1)
SPEC = grid_parse_specs.BOOK_70_APRIL
EXPECT_VERSIONS = {'TRAVEL': 1, 'LIFE': 216, 'SME': 36}
APRIL_PARTNER = 'Param Investopedia Private Limited'
APRIL_POLICIES = ('7103081561', '7103081544')
SLAB_NOTE = ('D-64 (Pooja 2026-09-09 "April Alone") + her 2026-09-03 "at '
             'that time we had only regular partners(70%) grid": the April '
             'slab is TYPE_1. s109.')


class _Rollback(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def _entry_counts():
    out = {}
    for t in models.MembershipTable.objects.filter(is_archived=False):
        out['%s/%s@%s' % (t.product, t.name, t.effective_month)] = \
            t.entries.count()
    return out


def versions_snapshot():
    return {v.pk: (v.product, v.partner_slab.code, str(v.effective_month),
                   v.status)
            for v in models.RateGridVersion.objects.select_related(
                'partner_slab')}


def main():
    ap = argparse.ArgumentParser(description='s109 April grid act.')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s109 APRIL GRID: %s' % ('APPLY - this WRITES' if opts.apply
                                  else 'DRY RUN - nothing is kept'))
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            raise SystemExit('No user %r on this instance.' % opts.actor)
    if opts.apply and actor is None:
        raise SystemExit('REFUSED: --apply needs --actor.')

    path = Path(ROOT) / SPEC['path_rel']
    if not path.exists():
        raise SystemExit('REFUSING: the April book is not at %s' % path)
    slab = models.PartnerSlab.objects.filter(code=SPEC['slab_code']).first()
    if slab is None:
        raise SystemExit('REFUSING: no PartnerSlab %s' % SPEC['slab_code'])
    partner = models.Partner.objects.filter(name=APRIL_PARTNER).first()
    if partner is None:
        raise SystemExit('REFUSING: no partner %r on this instance.'
                         % APRIL_PARTNER)
    april_pols = list(models.Policy.objects.filter(
        ingestion_batch__cycle_month=date(2026, 7, 1),
        issue_date__gte=APRIL, issue_date__lt=date(2026, 5, 1)))
    say('April-dated policies on the July cycle: %d -> %s'
        % (len(april_pols), sorted(p.policy_no for p in april_pols)))
    if sorted(p.policy_no for p in april_pols) != sorted(APRIL_POLICIES):
        raise SystemExit('REFUSING: the April-dated policy set is not the '
                         'one this act was written for.')
    if any(p.partner_id != partner.pk for p in april_pols):
        raise SystemExit('REFUSING: an April policy belongs to a partner '
                         'other than %s.' % APRIL_PARTNER)
    say('records before: %s' % {
        p.policy_no: (p.commission_record.status,
                      p.commission_record.hold_category)
        for p in april_pols if hasattr(p, 'commission_record')})

    before_versions = versions_snapshot()
    rc = 0
    try:
        with transaction.atomic():
            say('')
            say('[1] PARSE + LINT the April book (md5-pinned)')
            book = grid_loader.parse_book(str(path), SPEC)
            blocking = [f for f in book.findings
                        if f.severity == grid_loader.SEV_BLOCKING]
            if blocking:
                raise SystemExit('REFUSING: book-level BLOCKING %s'
                                 % sorted({f.code for f in blocking}))
            by_id = {b['block_id']: b for b in SPEC['blocks']}
            created = []
            say('')
            say('[2] PERSIST DRAFTS')
            for block in book.blocks:
                if not block.parsed:
                    continue
                grid_loader.lint_parsed_block(block, by_id[block.block_id])
                if block.blocking:
                    raise SystemExit('REFUSING: %s BLOCKING %s'
                                     % (block.block_id,
                                        sorted({f.code
                                                for f in block.blocking})))
                existing = blocking_version_for(block.product, slab, APRIL)
                if existing is not None:
                    say('  %s/%s@%s already version %s (%s) - skipped'
                        % (block.product, slab.code, APRIL, existing.pk,
                           existing.status))
                    continue
                version = grid_loader.persist_draft(
                    block, by_id[block.block_id], slab, APRIL, actor=actor,
                    source_ref=('%s: %s md5=%s block=%s repr=DISPLAYED'
                                % (SPEC['load_ref'], SPEC['label'],
                                   SPEC['md5'], block.block_id)),
                    rate_repr=grid_loader.RATE_REPR_DISPLAYED)
                created.append(version)
                say('  DRAFT %s/%s@%s -> version %s (%d cells)'
                    % (version.product, slab.code, APRIL, version.pk,
                       version.cells.count()))
            got = {str(v.product): v.cells.count() for v in created}
            if got != EXPECT_VERSIONS:
                say('  *** REFUSED: created %s, predicted %s'
                    % (got, EXPECT_VERSIONS))
                rc = 1

            say('')
            say('[3] ACTIVATE')
            for version in created:
                grid_loader.activate_version(version, actor=actor)
                version.refresh_from_db()
                say('  ACTIVE %s/%s@%s version %s' % (
                    version.product, slab.code, APRIL, version.pk))

            say('')
            say('[4] THE APRIL SLAB for %s' % partner.name)
            have = models.PartnerSlabAssignment.objects.filter(
                partner=partner, effective_month=APRIL, is_archived=False)
            if have.exists():
                say('  already assigned: %s' % [
                    (a.pk, a.slab.code) for a in have])
            else:
                row = partner_slabs.assign_slab(partner, slab, APRIL,
                                                actor=actor, note=SLAB_NOTE)
                say('  ASSIGNED %s effective %s (assignment %s)'
                    % (slab.code, APRIL, row.pk))

            say('')
            say('[5] THE PLATFORM-AUTHORED SME SUB-LINE TABLE @ %s' % APRIL)
            july_sub = models.MembershipTable.objects.filter(
                product=models.ProductLine.SME, name='sme_sub_line_map',
                effective_month=date(2026, 7, 1), is_archived=False).first()
            if july_sub is None:
                raise SystemExit('REFUSING: no July sme_sub_line_map table.')
            have_sub = models.MembershipTable.objects.filter(
                product=models.ProductLine.SME, name='sme_sub_line_map',
                effective_month=APRIL, is_archived=False).first()
            if have_sub is not None:
                say('  already present: table %s' % have_sub.pk)
            else:
                grid_membership.create_mapping_table(
                    models.ProductLine.SME, 'sme_sub_line_map',
                    july_sub.source_field, APRIL, actor=actor,
                    note=SLAB_NOTE[:200])
                say('  created sme_sub_line_map @ %s (source_field %r, as '
                    'the May-June act did)' % (APRIL, july_sub.source_field))

            say('')
            say('[6] THE DECLARED NAME PAIRS, per month (map_grid_names '
                '--apply): April TRAVEL + SME; the s109 Tata AIG travel pair '
                'onto the May-June and July tables too')
            counts_before = _entry_counts()
            for month, product in ((APRIL, 'TRAVEL'), (APRIL, 'SME'),
                                   (date(2026, 5, 1), 'TRAVEL'),
                                   (date(2026, 7, 1), 'TRAVEL')):
                args = ['map_grid_names', '--month', month.isoformat(),
                        '--product', product, '--apply']
                if actor is not None:
                    args += ['--actor', actor.username]
                args += ['--note', 's109 D-64 April grid / Tata AIG travel']
                out = io.StringIO()
                call_command(*args, stdout=out)
                tail = [l for l in out.getvalue().splitlines() if l.strip()]
                say('  %s %s: %s' % (month, product, tail[-1][:110]
                                     if tail else '(no output)'))
            counts_after = _entry_counts()
            for key in sorted(set(counts_before) | set(counts_after)):
                b, a = counts_before.get(key, 0), counts_after.get(key, 0)
                if a != b:
                    say('  entries %-40s %d -> %d' % (key, b, a))
            april_travel = models.MembershipTable.objects.filter(
                product=models.ProductLine.TRAVEL,
                name='travel_insurer_allowlist', effective_month=APRIL,
                is_archived=False).first()
            keys = set(april_travel.entries.values_list('source_key',
                                                        flat=True)) \
                if april_travel else set()
            for must in ('Tata AIG General Insurance Company Limited',
                         'Care Health Insurance Ltd'):
                if must not in keys:
                    say('  *** REFUSED: April travel allowlist lacks %r'
                        % must)
                    rc = 1

            say('')
            say('[7] NOTHING ELSE MAY MOVE')
            after_versions = versions_snapshot()
            changed = [(pk, before_versions.get(pk), after_versions.get(pk))
                       for pk in set(before_versions) | set(after_versions)
                       if before_versions.get(pk) != after_versions.get(pk)]
            for pk, b, a in sorted(changed):
                ok = (b is None and a is not None and a[2] == str(APRIL)
                      and a[3] == 'ACTIVE')
                say('  version %s: %s -> %s  %s' % (pk, b, a,
                                                    'ok' if ok else
                                                    '*** REFUSED'))
                if not ok:
                    rc = 1
            if len(changed) != len(EXPECT_VERSIONS):
                say('  *** REFUSED: %d version(s) changed, predicted %d'
                    % (len(changed), len(EXPECT_VERSIONS)))
                rc = 1
            for p in april_pols:
                p.refresh_from_db()
                rec = p.commission_record
                say('  %s still %s [%s] (the re-price is the next act)'
                    % (p.policy_no, rec.status, rec.hold_category))
                if rec.status != models.CommissionStatus.HOLD:
                    say('  *** REFUSED: a record moved inside this act.')
                    rc = 1

            if rc:
                transaction.set_rollback(True)
                say('')
                say('*** REFUSAL(S) - rolled back, nothing kept. ***')
            elif not opts.apply:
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
    if rc:
        return 1
    if opts.apply:
        say('')
        say('APPLIED: 3 April TYPE_1 versions ACTIVE, 1 slab assignment, '
            'the April membership tables mapped and the Tata AIG travel '
            'pair on every month. The two April travel policies price on '
            'the next cycle run (scripts/s109_july_reprice.py).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
