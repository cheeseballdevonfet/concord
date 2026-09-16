r"""DEMO STATE READ-BACK - what a demo or rehearsal left on a database.

READ-ONLY: writes nothing, takes no --apply. For the hosted instance run it
through the read wrapper, which never prints the URL:

    .\scripts\hosted_read.ps1 -Act demo_state_readback.py -ActArgs '--cycle','2026-07'
    .venv\Scripts\python scripts\demo_state_readback.py --cycle 2026-07   # local

Prints, for the cycle: record status counts and priced net; the standing
reconciliation verdicts per insurer; every reconciliation run and closure
batch created since --since (default today); payout batches with their
status and net; ledger entries; and every audit row since --since, grouped
by action and actor - so a rehearsal can be told apart from the demo.
"""
import argparse
import os
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'demo-readback-throwaway'

import django                                              # noqa: E402
django.setup()

from django.utils import timezone                          # noqa: E402
from core import db_target, models, recon                  # noqa: E402


def say(msg=''):
    print(msg, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cycle', required=True, help='YYYY-MM')
    ap.add_argument('--since', default='', help='YYYY-MM-DD (default today)')
    opts = ap.parse_args()
    year, month = (int(p) for p in opts.cycle.split('-'))
    cycle = date(year, month, 1)
    since_day = (datetime.strptime(opts.since, '%Y-%m-%d').date()
                 if opts.since else timezone.localdate())
    since = timezone.make_aware(datetime.combine(since_day, time.min))
    db_target.print_banner(say)
    say('READ-ONLY. cycle %s, activity since %s' % (cycle, since_day))

    recs = models.CommissionRecord.objects.filter(
        policy__ingestion_batch__cycle_month=cycle)
    say('')
    say('records: %s' % dict(Counter(recs.values_list('status', flat=True))))
    priced = [n for s, n in recs.values_list('status', 'net_payable')
              if s in models.MONEY_REQUIRED_STATUSES and n is not None]
    say('priced net: %s' % sum(priced))
    in_chain = recs.exclude(current_step='').exclude(current_step__isnull=True)
    say('in the approval chain: %s' % dict(Counter(
        in_chain.values_list('current_step', flat=True))))

    items, counts = recon.standing_items(cycle)
    say('')
    say('reconciliation standing: %s' % counts)
    per = defaultdict(Counter)
    for item in items:
        per[item.commission_record.policy.insurer][item.match_result] += 1
    for insurer, c in sorted(per.items()):
        say('  %-52s %s' % (insurer[:52], dict(c)))

    say('')
    say('reconciliation runs since %s:' % since_day)
    for run in models.ReconciliationRun.objects.filter(
            cycle_month=cycle, created_at__gte=since).order_by('created_at'):
        say('  run %s %s %s by %s: %s' % (
            run.pk, run.created_at.strftime('%H:%M'), run.original_filename,
            run.uploaded_by, run.item_counts()))

    say('')
    say('closure batches since %s:' % since_day)
    for b in models.IngestionBatch.objects.filter(
            cycle_month=cycle, created_at__gte=since).order_by('created_at'):
        say('  batch %s %s %s %s: %s' % (b.pk, b.created_at.strftime('%H:%M'),
                                        b.status, b.original_filename,
                                        b.counts()))

    say('')
    say('payout batches:')
    for b in models.PayoutBatch.objects.filter(month=cycle).select_related(
            'partner').order_by('pk'):
        members = models.CommissionRecord.objects.filter(
            payout_batch=b).count()
        say('  batch %s %-40s %-10s net %s members %d' % (
            b.pk, b.partner.name[:40], b.status, b.total_net_payable,
            members))
        for e in models.PaymentLedgerEntry.objects.filter(batch=b):
            say('      ledger %s paid %s ref %s on %s' % (
                e.payment_status, e.amount_paid, e.payment_reference,
                e.paid_on))

    say('')
    say('audit rows since %s (action / actor):' % since_day)
    rows = Counter()
    for action, actor in models.AuditLog.objects.filter(
            timestamp__gte=since).values_list('action', 'actor__username'):
        rows[(action, actor)] += 1
    for (action, actor), n in sorted(rows.items()):
        say('  %4d  %-40s %s' % (n, action, actor))

    say('')
    say('approval, payout and ledger acts since %s, one by one:' % since_day)
    acts = (models.AuditLog.objects.filter(timestamp__gte=since)
            .filter(action__regex=r'^(approval_|payout_batch_|ledger_|'
                                  r'recon_hold_released)')
            .select_related('actor').order_by('timestamp'))
    for row in acts:
        label = row.entity_id
        if row.entity_type == 'CommissionRecord':
            rec = models.CommissionRecord.objects.filter(
                pk=row.entity_id).select_related('policy').first()
            if rec is not None:
                label = '%s (%s)' % (rec.policy.policy_no, rec.status)
        say('  %s %-24s %-18s %s %s' % (
            row.timestamp.strftime('%H:%M'), row.action,
            getattr(row.actor, 'username', None), row.entity_type, label))
    return 0


if __name__ == '__main__':
    sys.exit(main())
