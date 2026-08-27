r"""PARITY-1 - close the hosted partner-master gap: one partner, two aliases,
and the three client rows they unlock.

SEAM (c) - this writes to the PARTNER MASTER, and the partner master selects
which rate grid a policy reads. It needs its own sign-off. Writes NOTHING
without --apply; the whole transaction rolls back at the end of a dry run
and you still see the full before/after.

WHAT THE GAP IS. Local has carried, since 2026-08-02 / 2026-08-10, one
Partner (`MMPL - Naman Pansari`) and two PartnerAlias rows (`MMPL` ->that
partner, `Purple Finch Private Limited` -> the existing `Purple Finch`).
Hosted has none of the three, so three rows of the client's own July book
are HELD at hosted's front door with "Unresolved partner" and never became
policies at all. That is why hosted ends the July cycle at 186 records where
local reads 189.

Rs 0 RIDES ON THIS. All three policies are HOLD on local too - two are motor
(platform-held, D-03) and one is Purple Finch's HDFC renewal, which holds
AMBIGUOUS on the HDFC candidate set. rate_used and net_payable are NULL on
all three. This act does not move a rupee; it makes the two instances the
same system, so a number read off one is true of the other.

  D260866247               MMPL - Naman Pansari   MOTOR   platform-held
  D272795679               MMPL - Naman Pansari   MOTOR   platform-held
  2866 2074 3757 0801 000  Purple Finch           HEALTH  HDFC candidate set

NO SLAB IS ASSIGNED TO THE NEW PARTNER, ON PURPOSE. Local's partner 7 has a
NULL `partner_slab` FK and NO PartnerSlabAssignment row. Assigning one here
would create a NEW divergence rather than close one - and it would be
invisible, because both of that partner's policies hold on motor before the
slab is ever read. (`scripts/s101_july_reingest.py` DOES assign a slab to
every partner it creates; that is the right thing there and the wrong thing
here.)

WHY A NEW BATCH AND NOT A RE-VALIDATE. `ingestion.revalidate_batch` refuses
a CONSOLIDATED batch outright (ingestion.py:891-895), and
`s101_july_reingest.py` refuses a second run against the same database by
design. The only sanctioned route to a HELD row that has already been
consolidated past is a fresh IngestionBatch over the same corrected copy.
De-duplication is on `dedup_key` (canonical insurer | policy_no | issue_date
| customer_name): a row matching an existing Policy on that key AND on the
full content signature lands DUPLICATE and creates nothing, so the second
ingest is idempotent at the POLICY level. It is noisy at the STAGING level -
a second batch appears on the Closure screen with the same filename, and its
unresolved-partner HELD rows (Tirupati, BIKI BANERJEE) are staged again.
That costs Rs 0 and is visible; it is the price of the only safe route.

THE ONE THING THAT TURNS THIS INTO A STOP is an "Identity conflict" HELD
row. It means a Policy on the target has drifted from the book on a
content-signature field, and re-ingesting would not correct it - it would
hide it. The act REFUSES on any such row.

THE CORRECTED COPY is regenerated here from the md5-pinned source book by
the same one-cell correction s101 made (D-34: policy 12-8453-0000012384-11,
issue date '15-072026' -> '15-07-2026'), so nothing depends on an operator's
local file. openpyxl output is not byte-reproducible, so the COPY's md5 is
reported, never pinned; the SOURCE's md5 is pinned and asserted.

USAGE:
    .venv\Scripts\python scripts\s104_parity1_partner_master.py --actor <user>
    .venv\Scripts\python scripts\s104_parity1_partner_master.py --sandbox <copy.sqlite3> --actor admin --apply
    .\scripts\hosted_apply.ps1 -Act s104_parity1_partner_master.py

NOTE ON --actor: hosted_apply.ps1 calls the act with `--apply` and NOTHING
else, so the DEFAULT below is what lands on the audit rows of the live
database. It must be a user that exists there.
"""
import argparse
import collections
import hashlib
import math
import os
import sys
import traceback
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set - '
                         'pick one target.')
    path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's104-parity1-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                                # noqa: E402
django.setup()

import openpyxl                                              # noqa: E402
from django.core.management import call_command                # noqa: E402
from django.db import connection, transaction                  # noqa: E402
from django.db.migrations.executor import MigrationExecutor    # noqa: E402
from core import (approvals, calc_runs, db_target, ingestion,  # noqa: E402
                  models, partners, source_templates)

CYCLE = date(2026, 7, 1)
BOOK = os.path.join(ROOT, 'client_data',
                    'Master payout July __to be shared for Tanish.xlsx')
BOOK_MD5 = '912e9f60b681cdf8aaeb9e887c2dacfd'
COPY_BASENAME = 'Master payout July - PARITY-1 (s104).xlsx'
DATE_FIX_POLICY = '12-8453-0000012384-11'
DATE_FIX_BEFORE = '15-072026'
DATE_FIX_AFTER = '15-07-2026'
DUP_HEADER = 'GST'
DUP_HEADER_RENAMED = 'GST (template block, unmapped)'

NEW_PARTNER = {
    'name': 'MMPL - Naman Pansari',
    'partner_type': 'TYPE_1',
    'gst_registered': True,
    'tds_basis': 'ORGANISATION',
}
# (alias spelling, the canonical partner it points at)
ALIASES = (
    ('MMPL', 'MMPL - Naman Pansari'),
    ('Purple Finch Private Limited', 'Purple Finch'),
)
# The three policies these three rows unlock, and why each still HOLDs.
UNLOCKS = {
    'D260866247': 'MOTOR - platform-held (D-03)',
    'D272795679': 'MOTOR - platform-held (D-03)',
    '2866 2074 3757 0801 000': 'HEALTH - HDFC candidate set, or the '
                               '[VERSION] slab hold if GRID-1 has not run',
}
NOTE = ('s104 PARITY-1 (2026-08-27): the hosted partner master was short '
        'one partner and two aliases that local has carried since '
        '2026-08-02 / 2026-08-10, holding three rows of the client July '
        'book at the front door. Rs 0 moves; this closes the divergence.')

STATE = {'created': 0, 'aliased': 0, 'new_policies': 0}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def md5_of(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def snapshot():
    rows = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .values_list('policy_id', 'policy__policy_no', 'status',
                       'net_payable', 'rate_used', 'hold_reason'))
    for pk, policy_no, status, net, rate, hold in qs:
        rows[pk] = {'policy_no': policy_no, 'status': status, 'net': net,
                    'rate': rate, 'hold': hold or ''}
    return rows


def preconditions():
    say('[0] PRECONDITIONS')
    pending = pending_migrations()
    if pending:
        raise SystemExit('REFUSING: pending migration(s) %s - migrate first '
                         '(hosted migrates at deploy).' % ', '.join(pending))
    say('    migrations: none pending')

    if not os.path.exists(BOOK):
        raise SystemExit('REFUSING: the book is not at %s' % BOOK)
    have = md5_of(BOOK)
    if have != BOOK_MD5:
        raise SystemExit('REFUSING: %s has md5 %s, expected %s - not the '
                         'file this act was written for.'
                         % (os.path.basename(BOOK), have, BOOK_MD5))
    say('    source book md5 %s: OK' % BOOK_MD5)

    target = ingestion.resolve_partner(ALIASES[1][1])
    if target is None:
        raise SystemExit('REFUSING: the alias target %r does not resolve on '
                         'this database - the master is not in the state '
                         'this act was written against.' % ALIASES[1][1])
    say('    alias target %r resolves -> %s (id %d)'
        % (ALIASES[1][1], target.name, target.pk))

    wanted = [NEW_PARTNER['name']] + [raw for raw, _c in ALIASES]
    present = [n for n in wanted if ingestion.resolve_partner(n) is not None]
    if len(present) == len(wanted):
        raise SystemExit(
            'ALREADY APPLIED: all three names already resolve on this '
            'database (%s). Nothing to do.' % ', '.join(present))
    if present:
        say('    PARTIAL: these already resolve and will be left alone: %s'
            % ', '.join(present))
    say('    to write: %s'
        % ', '.join(n for n in wanted if n not in present))

    prior = models.IngestionBatch.objects.filter(
        original_filename__endswith=COPY_BASENAME).first()
    if prior is not None:
        raise SystemExit('REFUSING: this act\'s book was already ingested '
                         'here as batch %d (%s, %s). The act runs once per '
                         'database.' % (prior.pk, prior.status,
                                        prior.cycle_month))
    template = models.SourceTemplate.objects.filter(
        name=source_templates.AUG25_TEMPLATE_NAME).first()
    if template is None:
        raise SystemExit('REFUSING: source template %r is not on this '
                         'database - run ensure_source_template first.'
                         % source_templates.AUG25_TEMPLATE_NAME)
    say('    template %r present' % template.name)
    return template


def act_1_master(actor):
    say('')
    say('[1] THE PARTNER MASTER (no slab is assigned - see the docstring)')
    if ingestion.resolve_partner(NEW_PARTNER['name']) is None:
        partner = partners.create_partner(dict(NEW_PARTNER), actor=actor)
        STATE['created'] += 1
        say('    CREATED  %-30s id %d  %s  GST  TDS %s  slab NONE'
            % (partner.name, partner.pk, partner.partner_type,
               partner.tds_basis))
        if partner.slab_assignments.filter(is_archived=False).exists() or \
                partner.partner_slab_id is not None:
            raise SystemExit('REFUSING: the new partner acquired a slab - '
                             'local carries none, so this would be a NEW '
                             'divergence.')
    else:
        say('    present  %s' % NEW_PARTNER['name'])

    for raw, canonical in ALIASES:
        if ingestion.resolve_partner(raw) is not None:
            say('    present  %-30s resolves already' % raw)
            continue
        target = ingestion.resolve_partner(canonical)
        if target is None:
            raise SystemExit('REFUSING: alias target %r does not resolve.'
                             % canonical)
        partners.add_alias(target, raw, actor=actor)
        STATE['aliased'] += 1
        say('    ALIAS    %-30s -> %s (id %d)' % (raw, target.name,
                                                  target.pk))

    for name in [NEW_PARTNER['name']] + [r for r, _c in ALIASES]:
        if ingestion.resolve_partner(name) is None:
            raise SystemExit('REFUSING: %r still does not resolve after the '
                             'writes.' % name)
    say('    all three names now resolve')


def act_2_corrected_copy(out_dir):
    say('')
    say('[2] THE CORRECTED COPY (regenerated from the pinned source)')
    os.makedirs(out_dir, exist_ok=True)
    copy = os.path.join(out_dir, COPY_BASENAME)
    wb = openpyxl.load_workbook(BOOK)
    ws = wb['Sheet1']
    headers = [c.value for c in ws[1]]
    col_policy = headers.index('Policy No.') + 1
    col_date = headers.index('Policy Issue Date') + 1
    hits = [r for r in range(2, ws.max_row + 1)
            if str(ws.cell(row=r, column=col_policy).value or '').strip()
            == DATE_FIX_POLICY]
    if len(hits) != 1:
        raise SystemExit('REFUSING: expected exactly one row for %s, found '
                         '%d.' % (DATE_FIX_POLICY, len(hits)))
    row = hits[0]
    before = ws.cell(row=row, column=col_date).value
    if before != DATE_FIX_BEFORE:
        raise SystemExit('REFUSING: %s row %d issue date is %r, expected %r.'
                         % (DATE_FIX_POLICY, row, before, DATE_FIX_BEFORE))
    ws.cell(row=row, column=col_date).value = DATE_FIX_AFTER
    dup_cols = [i + 1 for i, h in enumerate(headers) if h == DUP_HEADER]
    if len(dup_cols) != 2:
        raise SystemExit('REFUSING: expected exactly two %r headers, found '
                         '%s.' % (DUP_HEADER, dup_cols))
    dup_col = dup_cols[1]
    filled = sum(1 for r in range(2, ws.max_row + 1)
                 if ws.cell(row=r, column=dup_col).value not in (None, ''))
    if filled:
        raise SystemExit('REFUSING: the second %r column (%d) carries %d '
                         'values.' % (DUP_HEADER, dup_col, filled))
    ws.cell(row=1, column=dup_col).value = DUP_HEADER_RENAMED
    wb.save(copy)

    # Prove the copy differs from the source in exactly that one cell.
    src = openpyxl.load_workbook(BOOK, read_only=True,
                                 data_only=True)['Sheet1']
    dst = openpyxl.load_workbook(copy, read_only=True,
                                 data_only=True)['Sheet1']
    mapped = {headers.index(label) + 1
              for label in source_templates.AUG25_HEADERS.values()
              if label in headers}
    diffs, noise = [], 0
    for r1, r2 in zip(src.iter_rows(values_only=True),
                      dst.iter_rows(values_only=True)):
        for i, (a, b) in enumerate(zip(r1, r2)):
            if a == b:
                continue
            col = i + 1
            numeric = (isinstance(a, (int, float))
                       and isinstance(b, (int, float))
                       and not isinstance(a, bool) and not isinstance(b, bool))
            if (col not in mapped and numeric
                    and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-9)):
                noise += 1
                continue
            diffs.append((col, a, b))
    expected = [(col_date, DATE_FIX_BEFORE, DATE_FIX_AFTER),
                (dup_col, DUP_HEADER, DUP_HEADER_RENAMED)]
    if sorted(diffs) != sorted(expected):
        raise SystemExit('REFUSING: the copy differs from the source in %d '
                         'place(s), expected exactly 2: %s'
                         % (len(diffs), diffs[:10]))
    say('    copy %s' % COPY_BASENAME)
    say('    md5 %s (NOT pinned - openpyxl output is not byte-reproducible)'
        % md5_of(copy))
    say('    exactly 2 differences from the source: row %d date %r -> %r, '
        'header col %d %r -> %r; %d unmapped float cells re-serialised'
        % (row, DATE_FIX_BEFORE, DATE_FIX_AFTER, dup_col, DUP_HEADER,
           DUP_HEADER_RENAMED, noise))
    return copy


def act_3_ingest(copy, template, actor):
    say('')
    say('[3] INGEST + CONSOLIDATE (a NEW batch - revalidate refuses a '
        'CONSOLIDATED one)')
    batch = models.IngestionBatch.objects.create(
        cycle_month=CYCLE, source=template.source, source_template=template,
        original_filename=os.path.basename(copy), uploaded_by=actor,
        notes=NOTE[:500])
    with open(copy, 'rb') as fh:
        ingestion.ingest_workbook(batch, fh)
    say('    batch %d staged: %s' % (batch.pk, batch.counts()))

    by_reason = collections.Counter()
    for status, reason in batch.rows.exclude(
            status=models.IngestionRowStatus.VALID).values_list(
                'status', 'reason'):
        key = reason
        for prefix in ('Unresolved partner', 'Unresolved insurer',
                       'Duplicate of existing policy', 'Duplicate of row',
                       'Identity conflict'):
            if reason.startswith(prefix):
                key = prefix
                break
        by_reason[(status, key[:70])] += 1
    for (status, key), n in sorted(by_reason.items(),
                                   key=lambda kv: (-kv[1], kv[0])):
        say('      %-9s %4d  %s' % (status, n, key))

    conflicts = list(batch.rows.filter(reason__startswith='Identity '
                                                          'conflict'))
    if conflicts:
        for r in conflicts[:10]:
            say('      *** row %s %s: %s' % (r.source_row_number,
                                             r.policy_no, r.reason[:160]))
        raise SystemExit(
            'REFUSING: %d "Identity conflict" row(s). A policy on this '
            'database has drifted from the book on a content-signature '
            'field; re-ingesting would HIDE that, not correct it. '
            'Investigate each one.' % len(conflicts))
    say('      0 identity conflicts')

    valid = list(batch.rows.filter(status=models.IngestionRowStatus.VALID))
    say('    %d VALID row(s) -> policies:' % len(valid))
    for r in valid:
        say('      row %-4s %-28s %s' % (r.source_row_number,
                                         (r.policy_no or '?')[:28],
                                         r.partner_raw))
    unexpected = sorted({(r.policy_no or '').strip() for r in valid}
                        - set(UNLOCKS))
    if unexpected:
        raise SystemExit(
            'REFUSING: this ingest would create policies this act does not '
            'predict: %s. It is meant to unlock exactly the three rows the '
            'missing partner and aliases were holding.' % unexpected)
    n = ingestion.consolidate_batch(batch, actor=actor)
    STATE['new_policies'] = n
    say('    consolidated %d policies; final %s' % (n, batch.counts()))
    if n != len(UNLOCKS):
        raise SystemExit('REFUSING: consolidated %d policies, expected %d '
                         '(%s).' % (n, len(UNLOCKS),
                                    ', '.join(sorted(UNLOCKS))))
    return batch


def act_4_run_and_diff(actor, before):
    say('')
    say('[4] RECOMPUTE calc_runs.run_cycle(%s)' % CYCLE)
    summary = calc_runs.run_cycle(CYCLE, actor=actor, note=NOTE[:200])
    d = summary.as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'to_hold',
              'to_calculated', 'unchanged', 'skipped_total'):
        if k in d:
            say('    %-16s %s' % (k, d.get(k)))

    after = snapshot()
    rc = 0
    say('')
    say('[5] THE THREE NEW RECORDS')
    after_by_no = {}
    for r in after.values():
        after_by_no.setdefault(r['policy_no'], r)
    for pn, why in sorted(UNLOCKS.items()):
        r = after_by_no.get(pn)
        if r is None:
            say('    %-28s MISSING ***' % pn[:28])
            rc = 1
            continue
        say('    %-28s %s  rate=%s net=%s' % (pn[:28], r['status'],
                                              r['rate'], money(r['net'])))
        say('        expected: HOLD - %s' % why)
        if r['status'] != models.CommissionStatus.HOLD:
            say('        *** NOT A HOLD. This act is supposed to move Rs 0.')
            rc = 1
        if r['net'] is not None or r['rate'] is not None:
            say('        *** carries money: rate=%s net=%s'
                % (r['rate'], r['net']))
            rc = 1
        say('        hold: %s' % (r['hold'] or '(none)')[:150])

    say('')
    say('[6] NOTHING THAT ALREADY EXISTED MAY MOVE')
    moved = []
    for pk in sorted(set(before) & set(after)):
        x, y = before[pk], after[pk]
        if (x['status'], x['net'], x['rate'], x['hold']) != (
                y['status'], y['net'], y['rate'], y['hold']):
            moved.append(pk)
            say('    *** %-28s %s/%s/%s -> %s/%s/%s'
                % (y['policy_no'][:28], x['status'], x['rate'],
                   money(x['net']), y['status'], y['rate'],
                   money(y['net'])))
    if moved:
        say('    *** %d pre-existing record(s) moved. PARITY-1 adds rows; '
            'it never re-prices one.' % len(moved))
        rc = 1
    else:
        say('    %d pre-existing records, none moved' % len(before))

    net_b = sum((r['net'] or 0) for r in before.values()
                if r['status'] == 'CALCULATED')
    net_a = sum((r['net'] or 0) for r in after.values()
                if r['status'] == 'CALCULATED')
    say('')
    say('    records %d -> %d;  payable net %s -> %s (delta %s, expected '
        '0.00)' % (len(before), len(after), money(net_b), money(net_a),
                   money(net_a - net_b)))
    if net_a != net_b:
        say('    *** THE PAYABLE NET MOVED. This act must move Rs 0. ***')
        rc = 1
    return rc


def main():
    ap = argparse.ArgumentParser(description='s104 PARITY-1 master act.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows - MUST exist '
                         'in the target database. hosted_apply.ps1 does NOT '
                         'pass this, so the default is what lands there.')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    ap.add_argument('--out-dir',
                    default=os.path.join(os.path.expanduser('~'),
                                         'concord-backups'),
                    help='Where the corrected COPY is written.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        say('REFUSING: no user %r in this database. Pass --actor with one '
            'of: %s' % (opts.actor, ', '.join(sorted(
                models.User.objects.values_list('username', flat=True)))))
        return 2
    # partners.create_partner and partners.add_alias carry NO role gate of
    # their own - the gates (PARTNER_EDIT_ROLES) live in the view layer, so
    # an act calling the service directly must bring its own.
    if not approvals.can_act(getattr(actor, 'role', None),
                             models.APPROVAL_CHAIN[0]):
        say('REFUSING: %s has role %r, which may not write the partner '
            'master (ADMIN or OPERATIONS).'
            % (actor.username, getattr(actor, 'role', None)))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))

    before = snapshot()
    say('records in the July cycle: %d' % len(before))
    say('')

    rc = 0
    try:
        with transaction.atomic():
            template = preconditions()
            act_1_master(actor)
            copy = act_2_corrected_copy(opts.out_dir)
            act_3_ingest(copy, template, actor)
            rc = act_4_run_and_diff(actor, before)
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept. (The corrected COPY on '
                    'disk is a file, not a database row, and stays.)')
            elif rc != 0:
                transaction.set_rollback(True)
                say('')
                say('*** THE RUN DID NOT MATCH THE PREDICTION - rolled '
                    'back, nothing kept. Investigate before applying. ***')
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED: %d partner, %d alias(es), %d new policies, Rs 0 '
            'moved. On the HOSTED database this act is not finished until '
            'you also run an export + scripts/db_backup.py (the 3-day '
            'recovery window rule). Then `python scripts/parity_check.py '
            '--compare` should report no UNEXPLAINED difference.'
            % (STATE['created'], STATE['aliased'], STATE['new_policies']))
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
