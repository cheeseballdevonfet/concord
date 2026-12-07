"""STMT-ROWS-VIEW-1: the month's statement uploads, and what each read.

Signed off 2026-10-26 (frontend/design-reference/prototypes/Statement
Uploads (standalone).html; spec docs/mockup-specs/STMT-ROWS-VIEW-1-statement-
rows.md). Read-only. Before this, the rows a statement upload could not
read or match were never on any screen (hosted run 203: 679 unread rows,
reported only as a count).

Each row's result is one models.StatementRowResult, derived from the
STORED InsurerMisRowStatus - the server's verdict, never re-decided here.
Its sentence is written here in plain words from the stored status, the
stored reason and the row's own values; the stored reason text is not
changed (it is what past audits and tests read).

Times go out in India time (settings.TIME_ZONE), as approvals, ledger and
payouts send theirs: Django hands back UTC, and an upload at 13:47 IST
read 08:17 on the Reconcile screen (UPLOAD-TIME-UTC-1).
"""
import re
from collections import Counter

from django.db.models import Count
from django.utils import timezone

from core import models, recon

R = models.StatementRowResult
ST = models.InsurerMisRowStatus
UPLOAD_RESULTS = ('FAILED', 'NOTHING_READ', 'SOME_NOT_READ', 'RECONCILED',
                  'NO_STATEMENT')


def row_result(row):
    if row.status == ST.MATCHED:
        return R.MATCHED
    if row.status == ST.UNMATCHED:
        return R.NO_RECORD
    if row.status == ST.AMBIGUOUS:
        return R.CONFLICTING
    if row.status == ST.DUPLICATE:
        return R.REPEATED
    if row.reason == recon.NO_POLICY_REASON:
        return R.TOTAL_LINE
    return R.UNREAD


def _who(user):
    return (user.get_full_name() or user.username) if user is not None else ''


def _files(run):
    return [f for f in run.original_filename.split('; ') if f.strip()]


def _is_no_statement(run, rows_total):
    return (rows_total == 0 and run.original_filename.startswith(
        recon.NO_STATEMENT_FILENAME.split('%s')[0]))


def _money(v):
    return None if v is None else '{:,.2f}'.format(v)


def _list_rows(nums):
    nums = [str(n) for n in nums]
    if len(nums) <= 1:
        return 'Row ' + ''.join(nums)
    return 'Rows ' + ', '.join(nums[:-1]) + ' and ' + nums[-1]


def _row_counts(run_ids):
    """{run_id: Counter(StatementRowResult)} in two grouped queries - a month
    can hold hundreds of uploads and thousands of rows (browser pass,
    2026-10-26: reading every row of 207 uploads left the list loading)."""
    status_to = {ST.MATCHED: R.MATCHED, ST.UNMATCHED: R.NO_RECORD,
                 ST.AMBIGUOUS: R.CONFLICTING, ST.DUPLICATE: R.REPEATED,
                 ST.ERROR: R.UNREAD}
    out = {i: Counter() for i in run_ids}
    rows = models.InsurerMisRow.objects.filter(run_id__in=run_ids)
    for row in rows.values('run_id', 'status').annotate(n=Count('id')):
        out[row['run_id']][status_to[row['status']]] += row['n']
    for row in (rows.filter(status=ST.ERROR, reason=recon.NO_POLICY_REASON)
                .values('run_id').annotate(n=Count('id'))):
        out[row['run_id']][R.UNREAD] -= row['n']
        out[row['run_id']][R.TOTAL_LINE] += row['n']
    return out


def _insurer_names(run_ids):
    out = {i: set() for i in run_ids}
    for run_id, name in (models.InsurerMisRow.objects
                         .filter(run_id__in=run_ids, resolved_insurer__isnull=False)
                         .values_list('run_id', 'resolved_insurer__canonical_name')
                         .distinct()):
        out[run_id].add(name)
    return out


def _item_counts(run_ids):
    out = {i: Counter() for i in run_ids}
    items = models.ReconciliationItem.objects.filter(run_id__in=run_ids)
    for row in items.values('run_id', 'match_result').annotate(n=Count('id')):
        out[row['run_id']][row['match_result']] += row['n']
    for row in (items.filter(payout_hold=True, hold_state=models.HoldState.OPEN)
                .values('run_id').annotate(n=Count('id'))):
        out[row['run_id']]['on_hold'] = row['n']
    return out


def summary(run, counts=None, names=None, items=None):
    """One upload as the list shows it (counts may be passed in bulk)."""
    counts = counts if counts is not None else _row_counts([run.pk])[run.pk]
    names = names if names is not None else _insurer_names([run.pk])[run.pk]
    ic = items if items is not None else _item_counts([run.pk])[run.pk]
    total = sum(counts.values())
    items = {'MATCHED': ic['MATCHED'], 'MISMATCH': ic['MISMATCH'],
             'NOT_FOUND': ic['NOT_FOUND'], 'on_hold': ic['on_hold'],
             'total': ic['MATCHED'] + ic['MISMATCH'] + ic['NOT_FOUND']}
    no_stmt = _is_no_statement(run, total)
    if run.status == models.ReconciliationRunStatus.FAILED:
        result = 'FAILED'
    elif no_stmt:
        result = 'NO_STATEMENT'
    elif total and counts[R.UNREAD] + counts[R.TOTAL_LINE] == total:
        result = 'NOTHING_READ'
    elif counts[R.UNREAD] or counts[R.CONFLICTING]:
        result = 'SOME_NOT_READ'
    else:
        result = 'RECONCILED'
    insurers = sorted(names)
    if no_stmt:
        insurers = [run.original_filename[
            len(recon.NO_STATEMENT_FILENAME.split('%s')[0]):]]
    return {
        'id': run.pk, 'month': run.cycle_month.strftime('%Y-%m'),
        'status': run.status, 'result': result,
        'kind': 'no_statement' if no_stmt else 'statement',
        'filename': run.original_filename,
        'files': [] if no_stmt else _files(run),
        'insurers': insurers,
        'uploaded_by': _who(run.uploaded_by),
        'uploaded_at': timezone.localtime(run.created_at),
        'notes': run.notes,
        'rows': total,
        'row_counts': {k: counts.get(k, 0) for k in R.values},
        'records': {'matched': items['MATCHED'], 'mismatch': items['MISMATCH'],
                    'pending': items['NOT_FOUND'], 'on_hold': items['on_hold'],
                    'total': items['total']},
    }


def uploads_for(month):
    runs = list(models.ReconciliationRun.objects.filter(cycle_month=month)
                .select_related('uploaded_by').order_by('-created_at', '-id'))
    ids = [r.pk for r in runs]
    counts, names, items = _row_counts(ids), _insurer_names(ids), _item_counts(ids)
    return [summary(r, counts[r.pk], names[r.pk], items[r.pk]) for r in runs]


def _unread_reason(row):
    text = row.reason or ''
    m = re.match(r'Unparseable amount\(s\): (.*)\.$', text)
    if m:
        parts = []
        for name, val in re.findall(r"(premium|incoming_commission) ('.*?'|\S+?)(?:,|$)",
                                    m.group(1)):
            what = 'premium' if name == 'premium' else 'commission'
            parts.append('The %s in this row (%s) could not be read as an '
                         'amount.' % (what, val))
        if parts:
            return ' '.join(parts)
    m = re.match(r'Amount (premium|incoming_commission) out of range .*?: (.*)\.$', text)
    if m:
        what = 'premium' if m.group(1) == 'premium' else 'commission'
        return ('The %s (%s) is larger than any real policy - check the '
                'column.' % (what, m.group(2)))
    m = re.match(r"Unresolved insurer ('.*?'|\".*?\")", text)
    if m:
        return ('The insurer %s is not in the insurer master. Add it, or map '
                'this spelling to an insurer, then upload again.' % m.group(1))
    return text


def rows_for(run):
    """Every row of the upload with its result, its file and its sentence."""
    rows = list(run.mis_rows.select_related('resolved_insurer', 'matched_policy')
                .order_by('id'))
    multi = len(_files(run)) > 1
    month_long = run.cycle_month.strftime('%B %Y')
    items = {i.commission_record.policy_id: i for i in
             run.items.select_related('commission_record')}
    item_policy_nos = Counter(i.commission_record.policy.policy_no
                              for i in run.items.select_related('commission_record__policy'))
    by_key = {}
    for r in rows:
        if r.status == ST.AMBIGUOUS:
            by_key.setdefault(r.match_key, []).append(r)

    def file_of(r):
        return (r.raw or {}).get('_source_file', '')

    def ref(r):
        return ('row %d of %s' % (r.source_row_number, file_of(r))
                if multi and file_of(r) else 'row %d' % r.source_row_number)

    out = []
    for r in rows:
        res = row_result(r)
        record_id = None
        if res == R.TOTAL_LINE:
            reason = 'No policy number - read as a total or note line. Not used.'
        elif res == R.UNREAD:
            reason = _unread_reason(r)
        elif res == R.REPEATED:
            m = re.search(r'row (\d+)', r.reason or '')
            first = next((x for x in rows if m and x.pk != r.pk
                          and x.source_row_number == int(m.group(1))
                          and x.match_key == r.match_key
                          and x.status != ST.DUPLICATE), None)
            reason = ('The same as %s of this upload - counted once.'
                      % (ref(first) if first is not None
                         else 'row %s' % (m.group(1) if m else '?')))
        elif res == R.CONFLICTING:
            if item_policy_nos.get(r.policy_no, 0) > 1:
                reason = ('More than one Concord record this month has policy '
                          'number %s (a renewal reusing the number, for '
                          'example), so this row cannot be paired. Those '
                          'records are held until it is resolved.' % r.policy_no)
            else:
                sibs = sorted(by_key.get(r.match_key, [r]),
                              key=lambda x: (file_of(x), x.source_row_number))
                if multi:
                    named = ' and '.join(ref(x) for x in sibs)
                    named = named[0].upper() + named[1:]
                else:
                    named = _list_rows([x.source_row_number for x in sibs])
                reason = ('%s both name policy %s with different amounts, so '
                          'neither can be used. The record is held until the '
                          'statement is corrected.' % (named, r.policy_no))
        elif res == R.NO_RECORD:
            reason = ('No priced record for %s has policy %s with %s. Either '
                      'the policy is not in Concord for this month, or its '
                      'commission is held before reconciliation.'
                      % (month_long, r.policy_no,
                         r.resolved_insurer.canonical_name
                         if r.resolved_insurer_id else r.insurer_raw))
        else:
            reason = 'Paired with policy %s.' % r.policy_no
            item = items.get(r.matched_policy_id)
            if item is not None:
                record_id = item.commission_record_id
                if item.match_result != models.MatchResult.MATCHED:
                    reason += (" The record's check found a difference - see "
                               'the record.')
        out.append({
            'id': r.pk, 'row': r.source_row_number,
            'file': file_of(r) if multi else '',
            'policy_no': r.policy_no,
            'insurer': (r.resolved_insurer.canonical_name
                        if r.resolved_insurer_id else r.insurer_raw),
            'insurer_in_master': r.resolved_insurer_id is not None,
            'premium': _money(r.insurer_premium),
            'commission': _money(r.incoming_commission),
            'result': res, 'reason': reason, 'record_id': record_id,
        })
    return out


def no_statement_detail(run):
    held = run.items.filter(payout_hold=True)
    return {
        'insurer': run.original_filename[
            len(recon.NO_STATEMENT_FILENAME.split('%s')[0]):],
        'by': _who(run.uploaded_by), 'at': timezone.localtime(run.created_at),
        'note': run.notes,
        'held': held.count(),
        'released': held.filter(hold_state=models.HoldState.RELEASED).count(),
    }


def detail(run):
    s = summary(run)
    return {'upload': s,
            'rows': [] if s['kind'] == 'no_statement' else rows_for(run),
            'no_statement': (no_statement_detail(run)
                             if s['kind'] == 'no_statement' else None)}



# ---------------------------------------------------------------------------
# UNMATCHED-STMT-REPORT-1 (Pooja, mail 2026-10-30, item 6): every statement
# row of the month that no Concord record took, in ONE table the Reports
# screen shows and exports. Before this the rows were on screen one upload
# at a time only. Read-only; the row's result and reason are the SAME ones
# the upload drawer shows (row_result / rows_for), never re-decided here.
# ---------------------------------------------------------------------------

UNMATCHED_RESULTS = (R.NO_RECORD, R.UNREAD, R.CONFLICTING)
_RESULT_WORDS = {R.NO_RECORD: 'No record matched', R.UNREAD: 'Could not be read',
                 R.CONFLICTING: 'Conflicting'}


def _where_in_concord(key, by_no, staged_by_no):
    """Where this (normalised) policy number sits in Concord, in plain words -
    the line that tells the reader where to look. (text, record_id or None)."""
    from core import payouts
    if not key:
        return 'No policy number in the statement row.', None
    found = by_no.get(key, [])
    if found:
        parts, record_id = [], None
        for p in sorted(found, key=lambda x: (
                x.ingestion_batch.cycle_month.isoformat()
                if x.ingestion_batch_id else '', x.pk)):
            month = (p.ingestion_batch.cycle_month.strftime('%b %Y')
                     if p.ingestion_batch_id else 'no month')
            rec = getattr(p, 'commission_record', None)
            if rec is None:
                state = 'not calculated yet'
            else:
                state = payouts.DISPLAY_LABELS.get(payouts.display_status(rec),
                                                   rec.get_status_display())
                record_id = rec.pk
            parts.append('%s, %s, %s - %s' % (month, p.partner.name, p.insurer,
                                               state))
        return 'In Concord: ' + '; '.join(parts) + '.', record_id
    staged = staged_by_no.get(key)
    if staged is not None:
        state = {models.IngestionRowStatus.VALID: 'valid, waiting for Consolidate',
                 models.IngestionRowStatus.HELD: 'held',
                 models.IngestionRowStatus.ERROR: 'an error row'}.get(
                     staged.status, staged.status.lower())
        why = (staged.reason or '').strip()
        if len(why) > 120:
            why = why[:117] + '...'
        return ('In the %s policy file, not loaded yet - %s%s'
                % (staged.batch.cycle_month.strftime('%b %Y'), state,
                   (': ' + why) if why else '.'), None)
    return 'Not in Concord.', None


def unmatched_report(cycle, filters=None):
    """The report body (reports.build_report shape) for `cycle`: one row per
    statement row no record took - No record matched, Could not be read, or
    Conflicting - from the month's statement uploads. When an insurer's
    policy number appears again in a LATER upload of the month, only the
    later row counts (a re-upload that matched it removes it here)."""
    from core import normalize
    filters = filters or {}
    runs = list(models.ReconciliationRun.objects
                .filter(cycle_month=cycle)
                .exclude(status=models.ReconciliationRunStatus.FAILED)
                .order_by('created_at', 'id'))
    latest = {}          # (insurer key, policy key) -> (run, mis row, insurer)
    for run in runs:
        mis_rows = list(run.mis_rows.select_related('resolved_insurer').order_by('id'))
        for mis in mis_rows:
            if row_result(mis) in (R.TOTAL_LINE, R.REPEATED):
                continue
            insurer = (mis.resolved_insurer.canonical_name
                       if mis.resolved_insurer_id else (mis.insurer_raw or ''))
            key = (normalize.normalize_name(insurer),
                   normalize.normalize_policy_no(mis.policy_no or '')
                   or 'row-%d' % mis.pk)
            latest[key] = (run, mis, insurer)
    # The plain-words reason (rows_for) only for uploads that still hold an
    # unmatched row - a month can have hundreds of uploads, most all matched.
    info_by_run = {}
    for run, mis, _ in latest.values():
        if row_result(mis) in UNMATCHED_RESULTS and run.pk not in info_by_run:
            info_by_run[run.pk] = {r['id']: r for r in rows_for(run)}

    by_no, staged_by_no = {}, {}
    for p in models.Policy.objects.select_related('partner', 'ingestion_batch'):
        by_no.setdefault(normalize.normalize_policy_no(p.policy_no), []).append(p)
    for s in (models.IngestionRow.objects
              .exclude(status__in=(models.IngestionRowStatus.CONSOLIDATED,
                                   models.IngestionRowStatus.DUPLICATE))
              .select_related('batch').order_by('id')):
        staged_by_no[normalize.normalize_policy_no(s.policy_no or '')] = s

    insurer_f = (filters.get('insurer') or '').strip()
    partner_f = (filters.get('partner') or '').strip()
    product_f = (filters.get('product') or '').strip()
    rows = []
    for run, mis, insurer in latest.values():
        res = row_result(mis)
        if res not in UNMATCHED_RESULTS:
            continue
        info = info_by_run[run.pk].get(mis.pk) or {}
        if insurer_f and insurer_f not in (insurer, mis.insurer_raw):
            continue
        pkey = normalize.normalize_policy_no(mis.policy_no or '')
        found = by_no.get(pkey, []) if pkey else []
        if partner_f and not any(p.partner.name == partner_f for p in found):
            continue
        if product_f and not any(p.product == product_f for p in found):
            continue
        where, record_id = _where_in_concord(pkey, by_no, staged_by_no)
        rows.append({
            'id': 'mis-%d' % mis.pk,
            'status': None,
            'record_id': record_id,
            'cells': {
                'insurer': insurer,
                'policy_no': mis.policy_no or '',
                'premium': (None if mis.insurer_premium is None
                            else str(mis.insurer_premium)),
                'commission': (None if mis.incoming_commission is None
                               else str(mis.incoming_commission)),
                'result': _RESULT_WORDS[res],
                'where': where,
                'reason': info.get('reason') or mis.reason or '',
                'file': info.get('file') or run.original_filename,
                'row': mis.source_row_number,
                'uploaded': timezone.localtime(run.created_at).strftime('%Y-%m-%d'),
            },
        })
    rows.sort(key=lambda r: (r['cells']['insurer'], r['cells']['policy_no']))
    return {
        'columns': [
            {'key': 'insurer', 'label': 'Insurer', 'kind': 'text', 'align': 'left'},
            {'key': 'policy_no', 'label': 'Policy no. (statement)', 'kind': 'text',
             'align': 'left'},
            {'key': 'premium', 'label': 'Premium (statement)', 'kind': 'money',
             'align': 'right'},
            {'key': 'commission', 'label': 'Commission (statement)', 'kind': 'money',
             'align': 'right'},
            {'key': 'result', 'label': 'Result', 'kind': 'text', 'align': 'left'},
            {'key': 'where', 'label': 'Where it is in Concord', 'kind': 'text',
             'align': 'left'},
            {'key': 'reason', 'label': 'Reason', 'kind': 'text', 'align': 'left'},
            {'key': 'file', 'label': 'File', 'kind': 'text', 'align': 'left'},
            {'key': 'row', 'label': 'Row', 'kind': 'int', 'align': 'right'},
            {'key': 'uploaded', 'label': 'Uploaded', 'kind': 'date', 'align': 'left'},
        ],
        'rows': rows,
        'totals': None,
        'aging': None,
        'note': ('Statement rows of this month that no Concord record took: no '
                 'record matched, the row could not be read, or two rows '
                 'conflict. "Where it is in Concord" says whether the policy '
                 'number is in Concord under another month or partner, or only '
                 'in a policy file not loaded yet. A policy number that a later '
                 'upload of the month matched is not listed. Our records '
                 'missing from a statement are in the Pending report. The '
                 'partner and product filters keep only rows found in Concord.'),
        'blocked': None,
    }
