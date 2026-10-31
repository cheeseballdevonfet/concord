r"""partner_api_sync - stage a partner API pull, commit what is safe, and
give each partner it CREATES its slab. Tanish's standing GO: chat,
2026-10-07 ("do the API pull thing pls dont bother me ever again on that").

SEAM (c). Writes NOTHING without --apply; the dry run does every write
inside a transaction, shows the result, and rolls back.

WHAT IT DOES - nothing the Vendor Sync screen does not already do, in one
audited pass:
  1. core.vendor_sync.stage_payload - parse and classify every record.
  2. core.vendor_sync.commit_batch - NEW partners are created; a partner
     already in the master only GAINS what it lacks (a code, an alias, a
     state, a GSTIN, a PAN, an address). A record that DIFFERS from the
     master (GST status, TDS, code, GSTIN, PAN) is a CONFLICT and is never
     applied here; a different address is noted and left. That is a
     decision, taken on the Partners screen. A record with no usable TDS
     value, or an unknown partner type, is not created.
  3. Each partner this run created is assigned the slab whose code is its
     partner type (Regular = TYPE_1, SAAS = TYPE_2 - D-29), effective the
     first day of the month the API says the partner was created. A partner
     whose date cannot be read is left unassigned: its policies hold.

IT PRICES NOTHING and touches no policy or record.

USAGE:
    python scripts\partner_api_pull.py
    .venv\Scripts\python scripts\partner_api_sync.py --file client_data\partner_api_<date>\all_pages.json --actor admin
    ... --apply
    .\scripts\hosted_apply.ps1 -Act partner_api_sync.py -ActArgs '--file','client_data\partner_api_<date>\all_pages.json','--actor','tanish.ahire'
"""
import argparse
import json
import os
import re
import sys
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
    os.environ['CONCORD_SECRET_KEY'] = 'partner-api-sync-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, models, partner_slabs, vendor_sync  # noqa: E402

S = models.VendorRowStatus


def say(msg=''):
    print(msg, flush=True)


def created_month(raw):
    """First day of the month the API says the partner was created
    ('05/08/2026 12:45 PM' = 5 August), or None when it cannot be read."""
    m = re.match(r'\s*(\d{1,2})/(\d{1,2})/(\d{4})', str((raw or {}).get(
        'created_at') or ''))
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), 1)
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description='partner API sync')
    ap.add_argument('--file', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('PARTNER API SYNC: %s' % ('APPLY - this WRITES' if opts.apply
                                  else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a finance or admin user>.')
    if not vendor_sync.can_commit(actor):
        raise SystemExit('REFUSED: %s (%s) may not commit a partner sync.'
                         % (actor.username, actor.role))
    path = opts.file if os.path.isabs(opts.file) else os.path.join(
        ROOT, opts.file)
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            payload = json.load(fh)
    except (OSError, ValueError) as exc:
        raise SystemExit('REFUSED: cannot read %s: %s' % (path, exc))

    with transaction.atomic():
        before_ids = set(models.Partner.objects.values_list('pk', flat=True))
        before = len(before_ids)
        batch = vendor_sync.stage_payload(
            payload, source_label='api pull %s' % os.path.basename(
                os.path.dirname(path)), actor=actor,
            filename=os.path.basename(path))
        if batch.status != models.VendorSyncBatchStatus.STAGED:
            raise SystemExit('REFUSED: the payload did not stage: %s'
                             % batch.notes)
        counts = batch.counts()
        say('staged: %s' % counts)
        rows = list(batch.rows.order_by('source_index'))
        blocked = [r for r in rows if r.status == S.NEW
                   and r.commit_blocked_reason]
        why = Counter((r.status, (r.reason or '')[:100]) for r in rows
                      if r.status in (S.CONFLICT, S.ERROR))
        say('new partners the API cannot give us yet (%d): %s'
            % (len(blocked), ', '.join(sorted(r.vendor_code or r.name[:20]
                                              for r in blocked))))
        for (status, reason), n in why.most_common():
            say('    %2d %-8s %s' % (n, status, reason))

        summary = vendor_sync.commit_batch(batch, actor=actor)
        say('committed: created %d, aliases added %d, states filled %d, '
            'codes filled %d, GSTINs filled %d, PANs filled %d, addresses '
            'filled %d; left for a person %d'
            % (summary['created'], summary['aliases_added'],
               summary['state_filled'], summary['code_filled'],
               summary['gstin_filled'], summary['pan_filled'],
               summary['address_filled'], len(summary['skipped'])))

        assigned = 0
        for row in batch.rows.filter(status=S.COMMITTED).select_related(
                'matched_partner'):
            partner = row.matched_partner
            if (partner is None or partner.pk in before_ids
                    or partner.slab_assignments.exists()):
                continue                   # matched, not created by this run
            month = created_month(row.raw or {})
            slab = models.PartnerSlab.objects.filter(
                code=partner.partner_type).first()
            if month is None or slab is None:
                say('    NO SLAB  %s - %s; its policies hold until one is '
                    'assigned' % (partner.name, 'no readable created date'
                                  if month is None else 'no slab %s'
                                  % partner.partner_type))
                continue
            partner_slabs.assign_slab(
                partner, slab, month, actor=actor,
                note='partner API sync batch %s: type %s, created %s'
                     % (batch.pk, partner.partner_type,
                        (row.raw or {}).get('created_at')))
            assigned += 1
            say('    CREATED  %s (%s) - slab %s from %s'
                % (partner.name, partner.partner_code, slab.code, month))
        say('partners: %d -> %d; slabs assigned %d'
            % (before, models.Partner.objects.count(), assigned))
        if not opts.apply:
            transaction.set_rollback(True)
    say('')
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    say('APPLIED. No policy is re-priced by this act.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
