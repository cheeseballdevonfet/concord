r"""s112 RETIRE THE MISFILED UPLOAD - the August testing file that was loaded
into the JULY cycle on hosted, 2026-10-06. Tanish's standing GO of
2026-10-05 ("u have all my signoffs and GOs"); announced to him in chat
before it ran.

SEAM (c). Writes NOTHING without --apply; the dry run does the whole act
inside a transaction, shows the result, and rolls back.

WHAT HAPPENED (measured on a proven copy of hosted taken 2026-10-06 18:54).
At 16:57 IST pooja.shedge uploaded "Pooja Testing file august.xlsx" on the
Business Closure screen with the month selector still on July 2026 (the
screen opens on July), re-checked it and consolidated it. Ingestion batch
23, cycle 2026-07-01: 350 staged rows - 152 CONSOLIDATED, 153 HELD, 37
DUPLICATE, 8 ERROR. The 152 policies are ALL issued in August 2026 (net
premium 18,76,643.10) and now sit inside July: 342 July policies, 0 August.
No commission record exists on any of them - nobody has run a calculation
since. Two of the 152 (B8394714, VPC2053604000100) are July policies listed
again with a later issue date; they loaded as new because the upload was 80
minutes before RELIST-GUARD-1 was deployed.

WHY IT CANNOT STAY. Every payout surface scopes on cycle_month alone: the
next July calculation would price 152 August policies as July business and
move July's hold compositions with them. And de-dup is global, so the same
file uploaded under August comes back 152 DUPLICATES - she cannot put the
month right herself. There is no screen route for this.

WHAT IT DOES. Calls the tested management command retire_ingestion_batch
(W-6) for batch 23: the 152 policies, the batch and its 350 staged rows are
deleted, with ONE audit row (ingestion_batch_retired) carrying the filename,
cycle, template, counts and every policy number. The command's own belts
refuse if any policy carries a commission record, an approval, a hold
release or an insurer-statement match.

BELTS HERE. The batch is pinned by pk + filename + cycle + status + uploader
+ row counts + policy count, and every policy must be issued in August
2026; any drift refuses. Before/after: every rate and rupee on every July
record, the standing reconciliation and the approval rows must be
byte-identical, and July must be back to 190 policies - or it rolls back.

WHAT IT NEVER TOUCHES: her two approvals of the same afternoon (records 21
and 75 - real work on July, they stay), the audit log, any other batch.

USAGE:
    .venv\Scripts\python scripts\s112_retire_misfiled_upload.py --sandbox <copy> --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_retire_misfiled_upload.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import os
import sys
import traceback
from collections import Counter
from datetime import date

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
    os.environ['CONCORD_SECRET_KEY'] = 's112-retire-upload-throwaway'

import django                                              # noqa: E402
django.setup()

from django.core.management import call_command            # noqa: E402
from django.db import transaction                          # noqa: E402
from core import db_target, models, recon                  # noqa: E402

CYCLE = date(2026, 7, 1)
BATCH = 23
FILENAME = 'Pooja Testing file august.xlsx'
UPLOADER = 'pooja.shedge'
ROWS = {'CONSOLIDATED': 152, 'HELD': 153, 'DUPLICATE': 37, 'ERROR': 8}
POLICIES = 152
ISSUED_FROM, ISSUED_TO = date(2026, 8, 1), date(2026, 8, 31)
JULY_POLICIES_AFTER = 190


def say(msg=''):
    print(msg, flush=True)


def july_records():
    return models.CommissionRecord.objects.filter(
        policy__ingestion_batch__cycle_month=CYCLE)


def money_fingerprint():
    return {r.pk: (r.status, r.current_step, r.rate_used, r.gross_referral,
                   r.gst_amount, r.final_referral, r.tds_pct, r.tds_amount,
                   r.net_payable, r.incoming_commission, r.hold_reason)
            for r in july_records()}


def standing_counts():
    _items, counts = recon.standing_items(CYCLE)
    return counts


def july_policies():
    return models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE).count()


def identify():
    say('[1] IS THIS THE UPLOAD THE ACT WAS WRITTEN FOR (drift refuses)')
    batch = (models.IngestionBatch.objects.filter(pk=BATCH)
             .select_related('uploaded_by', 'source_template').first())
    if batch is None:
        raise SystemExit('REFUSED: no ingestion batch %d on this database - '
                         'already retired, or this is not hosted.' % BATCH)
    uploader = getattr(batch.uploaded_by, 'username', None)
    if (batch.original_filename != FILENAME or batch.cycle_month != CYCLE
            or batch.status != models.IngestionBatchStatus.CONSOLIDATED
            or uploader != UPLOADER):
        raise SystemExit(
            'REFUSED: batch %d is (%r, %s, %s, by %s) - not the measured '
            'upload (%r, %s, CONSOLIDATED, by %s).'
            % (BATCH, batch.original_filename, batch.cycle_month,
               batch.status, uploader, FILENAME, CYCLE, UPLOADER))
    rows = dict(Counter(batch.rows.values_list('status', flat=True)))
    if rows != ROWS:
        raise SystemExit('REFUSED: batch %d staged rows are %s, measured %s.'
                         % (BATCH, rows, ROWS))
    policies = list(models.Policy.objects.filter(ingestion_batch=batch))
    if len(policies) != POLICIES:
        raise SystemExit('REFUSED: batch %d made %d policies, measured %d.'
                         % (BATCH, len(policies), POLICIES))
    outside = [p.policy_no for p in policies
               if p.issue_date is None
               or not ISSUED_FROM <= p.issue_date <= ISSUED_TO]
    if outside:
        raise SystemExit('REFUSED: %d of its policies are not issued in '
                         'August 2026 (%s) - this is not a pure wrong-month '
                         'upload.' % (len(outside), ', '.join(outside[:5])))
    say('    batch %d: %s, cycle %s, %s, by %s, template %s'
        % (BATCH, FILENAME, batch.cycle_month, batch.status, uploader,
           batch.source_template.name if batch.source_template_id else None))
    say('    staged rows %s' % rows)
    say('    %d policies, every one issued in August 2026, net premium %s'
        % (len(policies), sum(p.net_premium or 0 for p in policies)))
    return batch


def verify(before_money, before_standing, before_approvals):
    say('')
    say('[3] AFTER')
    rc = 0
    if money_fingerprint() != before_money:
        say('    *** a July record MOVED - rolling back ***')
        rc = 1
    else:
        say('    every status, rate and rupee on all %d July records '
            'byte-identical' % len(before_money))
    counts = standing_counts()
    say('    standing reconciliation: %s' % counts)
    if counts != before_standing:
        say('    *** the standing reconciliation MOVED - rolling back ***')
        rc = 1
    if models.Approval.objects.count() != before_approvals:
        say('    *** approval rows moved - history must not change ***')
        rc = 1
    else:
        say('    approval rows: %d, unchanged' % before_approvals)
    left = july_policies()
    say('    July policies: %d (want %d)' % (left, JULY_POLICIES_AFTER))
    if left != JULY_POLICIES_AFTER:
        rc = 1
    if models.IngestionBatch.objects.filter(pk=BATCH).exists():
        say('    *** batch %d still exists ***' % BATCH)
        rc = 1
    audit = models.AuditLog.objects.filter(
        action='ingestion_batch_retired', entity_id=str(BATCH)).first()
    if audit is None or len(audit.before_values.get(
            'policy_numbers', [])) != POLICIES:
        say('    *** the audit row does not carry the %d policy numbers ***'
            % POLICIES)
        rc = 1
    else:
        say('    audit row %s keeps the filename, the counts and all %d '
            'policy numbers' % (audit.pk, POLICIES))
    return rc


class _Rollback(Exception):
    pass


def main():
    ap = argparse.ArgumentParser(description='s112 retire the misfiled '
                                             'August upload')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 RETIRE MISFILED UPLOAD: %s'
        % ('APPLY - this WRITES' if opts.apply
           else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <an admin user>.')
    if actor.role != models.Role.ADMIN:
        raise SystemExit('REFUSED: %s has role %r - retiring a consolidated '
                         'upload is an ADMIN act.'
                         % (actor.username, actor.role))
    say('ACTOR: %s (%s)' % (actor.username, actor.role))
    say('')
    rc = 0
    try:
        with transaction.atomic():
            before_money = money_fingerprint()
            before_standing = standing_counts()
            before_approvals = models.Approval.objects.count()
            say('BEFORE: July policies %d, July records %d, standing %s'
                % (july_policies(), len(before_money), before_standing))
            say('')
            identify()
            say('')
            say('[2] RETIRING (retire_ingestion_batch, W-6)')
            call_command('retire_ingestion_batch', str(BATCH), apply=True,
                         confirm_filename=FILENAME, actor=actor.username,
                         stdout=open(os.devnull, 'w'))
            say('    batch %d, its %d policies and its %d staged rows deleted'
                % (BATCH, POLICIES, sum(ROWS.values())))
            rc = verify(before_money, before_standing, before_approvals)
            if rc:
                transaction.set_rollback(True)
                say('')
                say('*** VERIFY FAILED - rolled back, nothing kept. ***')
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
    say('')
    say('APPLIED.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
