r"""s108 READBACK - a read-only snapshot of the state the s108 acts depend on.

READ-ONLY BY CONSTRUCTION: no --apply, no write path, no transaction. It
prints, for whichever database this shell points at (local by default;
hosted through .\scripts\hosted_read.ps1 -Act s108_readback.py):

  - the DATABASE TARGET banner, migration state
  - users (username / role / active)
  - the partner-master names PARITY-1 / MMPL-1 turn on, and how each resolves
  - the three policies PARITY-1 unlocks and their commission records
  - the July cycle: records by status, payable net, hold categories
  - DocumentConfig rows for PAYMENT_TERMS (D-30)
  - the AUG25 source template (present? date order declared?)
  - ingestion batches on the July cycle

Usage:
    .venv\Scripts\python scripts\s108_readback.py
    .\scripts\hosted_read.ps1 -Act s108_readback.py
"""
import os
import sys
from collections import Counter
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's108-readback-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import connection                           # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (db_target, document_config, ingestion, models,  # noqa: E402
                  partner_slabs, source_templates)

CYCLE = date(2026, 7, 1)
NAMES = ('MMPL - Naman Pansari', 'MMPL', 'Purple Finch Private Limited',
         'Purple Finch')
POLICIES = ('D260866247', 'D272795679', '2866 2074 3757 0801 000')


def say(msg=''):
    print(msg, flush=True)


def main():
    if '--apply' in sys.argv:
        raise SystemExit('s108_readback.py is READ-ONLY; it has no --apply.')
    db_target.print_banner(say)
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    applied = sorted(str(k[1]) for k in executor.loader.applied_migrations
                     if k[0] == 'core')
    say('migrations: %d applied to core, latest %s; pending: %s'
        % (len(applied), applied[-1] if applied else '-',
           [str(m) for m, _b in plan] or 'none'))
    say('')
    say('USERS')
    for u in models.User.objects.order_by('username'):
        say('  %-16s role=%-12s active=%s' % (u.username,
                                               getattr(u, 'role', '?'),
                                               u.is_active))
    say('')
    say('PARTNER MASTER')
    for name in NAMES:
        p = ingestion.resolve_partner(name)
        if p is None:
            say('  %-30s -> (does not resolve)' % name)
            continue
        res = partner_slabs.slab_for(p, CYCLE)
        say('  %-30s -> id %-3s %-28s type=%s gst=%s tds=%s slab@Jul=%s'
            % (name, p.pk, p.name, p.partner_type, p.gst_registered,
               p.tds_basis, getattr(res, 'slab', None) or '(none)'))
    say('')
    say('THE THREE POLICIES')
    for pn in POLICIES:
        rows = list(models.Policy.objects.filter(policy_no=pn))
        if not rows:
            say('  %-26s (no such policy)' % pn)
        for pol in rows:
            rec = models.CommissionRecord.objects.filter(policy=pol).first()
            say('  %-26s pk=%s partner=%s product=%s issued=%s batch=%s'
                % (pn, pol.pk, pol.partner.name if pol.partner_id else '-',
                   pol.product, pol.issue_date, pol.ingestion_batch_id))
            if rec is None:
                say('      (no commission record)')
            else:
                say('      %s rate=%s net=%s cat=%s reason=%s'
                    % (rec.status, rec.rate_used, rec.net_payable,
                       rec.hold_category, (rec.hold_reason or '')[:90]))
    say('')
    say('JULY CYCLE')
    qs = models.CommissionRecord.objects.filter(
        policy__ingestion_batch__cycle_month=CYCLE)
    by_status = Counter(qs.values_list('status', flat=True))
    say('  records %d: %s' % (qs.count(), dict(by_status)))
    net = sum((r or Decimal('0')) for r in qs.filter(
        status='CALCULATED').values_list('net_payable', flat=True))
    say('  payable net (CALCULATED): %s' % format(net, ',.2f'))
    cats = Counter(qs.filter(status='HOLD').values_list('hold_category',
                                                         flat=True))
    say('  hold categories: %s' % dict(cats))
    runs = models.CalculationRun.objects.filter(cycle_month=CYCLE) \
        if hasattr(models, 'CalculationRun') else []
    if runs:
        last = runs.order_by('-id').first()
        say('  calc runs: %d, latest id %s at %s' % (
            runs.count(), last.pk, getattr(last, 'created_at', '?')))
    last = (models.AuditLog.objects.filter(action='calc_run_executed')
            .order_by('-id').first())
    if last is not None:
        say('  latest calc run audit row: id %s at %s actor=%s'
            % (last.pk, str(last.timestamp)[:19],
               last.actor and last.actor.username))
    say('')
    say('DOCUMENT CONFIG')
    for key in ('PAYMENT_TERMS', 'HSN_SAC_CODE', 'HOME_STATE_CODE',
                'ENTITY_NAME'):
        rows = list(models.DocumentConfig.objects.filter(key=key)
                    .order_by('effective_month', 'id'))
        say('  %-16s resolves@Jul=%r  rows=%s'
            % (key, document_config._resolve(key, CYCLE),
               [(r.pk, str(r.effective_month), r.value,
                 'ARCHIVED' if r.is_archived else 'active') for r in rows]))
    say('')
    say('SOURCE TEMPLATES')
    fields = [f.name for f in models.SourceTemplate._meta.fields]
    datef = [f for f in fields if 'date' in f.lower()]
    for t in models.SourceTemplate.objects.order_by('id'):
        say('  id %-3s %-55s %s' % (t.pk, t.name[:55],
                                    {f: getattr(t, f) for f in datef}))
    say('  AUG25 template name: %r' % source_templates.AUG25_TEMPLATE_NAME)
    say('')
    say('INGESTION BATCHES (July cycle)')
    for b in models.IngestionBatch.objects.filter(
            cycle_month=CYCLE).order_by('id'):
        say('  batch %-3s %-10s %s' % (b.pk, b.status,
                                       b.original_filename[:70]))
    say('')
    say('PROVENANCE (audit rows behind the hosted-owed items)')
    for action in ('document_config_created', 'partner_created',
                   'partner_alias_added', 'partner_commercials_updated',
                   'PARTNER_SLAB_ASSIGNED'):
        rows = models.AuditLog.objects.filter(action=action).order_by('id')
        say('  %-28s %d row(s)' % (action, rows.count()))
        for r in rows.order_by('-id')[:6]:
            say('      id %-5s %s actor=%s obj=%s/%s'
                % (r.pk, str(getattr(r, 'timestamp', ''))[:19],
                   getattr(r, 'actor', None) and r.actor.username,
                   r.entity_type, r.entity_id))
    for b in models.IngestionBatch.objects.filter(
            original_filename__contains='PARITY-1'):
        say('  PARITY-1 batch %s created %s by %s' % (
            b.pk, str(getattr(b, 'created_at', getattr(b, 'uploaded_at', '?')))[:19],
            b.uploaded_by and b.uploaded_by.username))
    for a in models.PartnerAlias.objects.filter(
            raw_name__in=('MMPL', 'Purple Finch Private Limited')):
        say('  alias %-30s -> partner %s (row id %s)'
            % (a.raw_name, a.partner_id, a.pk))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
