"""STMT-TRACKER-1: which insurers' statements are in, month by month.

One row per insurer, one column per month; each cell is one
`models.StatementTrackerState`. Read-only and derived on every call from
data that already exists - nothing here writes, and no state is stored:

- UPLOADED - a RECONCILED run of the month staged at least one statement
  row resolved to the insurer (the same test as recon.statement_run_for).
- PENDING - the insurer has consolidated policies in the month and no
  statement was read. A no-statement record (recon.record_no_statement,
  D-74) is a line UNDER Pending, never a status of its own: the statement
  has still not come.
- UNKNOWN - no statement read, and the month's policy file is uploaded but
  not consolidated, so Concord cannot know whom to expect.
- NONE - no policy and no statement that month: nothing is awaited.

Signed-off mockup: frontend/design-reference/prototypes/Statement Tracker
(standalone).html; spec docs/mockup-specs/STMT-TRACKER-1-statement-tracker.md.
"""
from collections import defaultdict
from datetime import date

from django.db.models import Count, Q

from core import models, recon

S = models.StatementTrackerState
MAX_MONTHS = 6


def _add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1)


def _who(user):
    if user is None:
        return ''
    return user.get_full_name() or user.username


def _first_data_month():
    """The earliest month with a policy upload or a statement upload."""
    firsts = [qs.order_by('cycle_month').values_list('cycle_month', flat=True)
              .first() for qs in (models.IngestionBatch.objects.all(),
                                  models.ReconciliationRun.objects.all())]
    firsts = [f.replace(day=1) for f in firsts if f is not None]
    return min(firsts) if firsts else None


def month_columns(month, months=MAX_MONTHS):
    """Up to `months` month starts ending at `month`, never before the
    first month that has any data (a chosen month is always shown)."""
    month = month.replace(day=1)
    start = _add_months(month, -(max(1, min(months, MAX_MONTHS)) - 1))
    first = _first_data_month()
    if first is not None and first > start:
        start = min(first, month)
    cols, cur = [], start
    while cur <= month:
        cols.append(cur)
        cur = _add_months(cur, 1)
    return cols


def _no_statement_runs(cols):
    """{(insurer_id, month): run} for each month's latest no-statement
    record. Keyed on the insurer named in the run's filename; when the
    insurer has been renamed since, on its records' insurer instead."""
    prefix = recon.NO_STATEMENT_FILENAME.split('%s')[0]
    by_name = {i.canonical_name: i.pk for i in models.Insurer.objects.all()}
    out = {}
    runs = (models.ReconciliationRun.objects
            .filter(cycle_month__in=cols,
                    status=models.ReconciliationRunStatus.RECONCILED,
                    original_filename__startswith=prefix)
            .annotate(rows=Count('mis_rows')).filter(rows=0)
            .select_related('uploaded_by').order_by('id'))
    for run in runs:
        ins = by_name.get(run.original_filename[len(prefix):])
        if ins is None:
            ins = (run.items.values_list(
                'commission_record__policy__insurer_ref', flat=True).first())
        if ins is not None:
            out[(ins, run.cycle_month)] = run
    return out


def tracker(month, months=MAX_MONTHS, user=None):
    """The tracker for the months ending at `month`:
    {month, months: [...], insurers: [...], others, can_upload}."""
    cols = month_columns(month, months)

    # Consolidated policies per insurer and month.
    policies = defaultdict(int)
    for row in (models.Policy.objects
                .filter(ingestion_batch__cycle_month__in=cols,
                        insurer_ref__isnull=False)
                .values('insurer_ref', 'ingestion_batch__cycle_month')
                .annotate(n=Count('id'))):
        policies[(row['insurer_ref'],
                  row['ingestion_batch__cycle_month'])] = row['n']
    has_policy_month = {m for (_i, m) in policies}
    open_upload_month = set(models.IngestionBatch.objects.filter(
        cycle_month__in=cols,
        status__in=[models.IngestionBatchStatus.UPLOADED,
                    models.IngestionBatchStatus.VALIDATED])
        .values_list('cycle_month', flat=True))
    unknown_month = {m for m in open_upload_month
                     if m not in has_policy_month}

    # Statement rows read per insurer and month (RECONCILED runs only).
    reads = {}
    for row in (models.InsurerMisRow.objects
                .filter(run__cycle_month__in=cols,
                        run__status=models.ReconciliationRunStatus.RECONCILED,
                        resolved_insurer__isnull=False)
                .values('resolved_insurer', 'run__cycle_month')
                .annotate(rows=Count('id'),
                          matched=Count('id', filter=Q(
                              status=models.InsurerMisRowStatus.MATCHED)))):
        reads[(row['resolved_insurer'], row['run__cycle_month'])] = {
            'rows': row['rows'], 'matched': row['matched'], 'runs': []}
    run_ids = defaultdict(set)
    for ins, month_, run_id in (models.InsurerMisRow.objects
                                .filter(run__cycle_month__in=cols,
                                        run__status=models.ReconciliationRunStatus.RECONCILED,
                                        resolved_insurer__isnull=False)
                                .values_list('resolved_insurer',
                                             'run__cycle_month', 'run_id')
                                .distinct()):
        run_ids[(ins, month_)].add(run_id)
    runs = {r.pk: r for r in models.ReconciliationRun.objects.filter(
        pk__in={i for ids in run_ids.values() for i in ids})
        .select_related('uploaded_by')}

    no_stmt = _no_statement_runs(cols)
    layouts = {}
    for m in (models.MisColumnMapping.objects
              .filter(is_active=True, insurer__isnull=False)
              .order_by('name')):
        layouts.setdefault(m.insurer_id, m.name)

    shown = ({i for (i, _m) in policies} | {i for (i, _m) in reads}
             | {i for (i, _m) in no_stmt} | set(layouts))
    insurers = {i.pk: i for i in models.Insurer.objects.filter(pk__in=shown)}

    rows = []
    for ins in sorted(insurers.values(), key=lambda i: i.canonical_name.lower()):
        cells = []
        for m in cols:
            key = (ins.pk, m)
            read = reads.get(key)
            cell = {'month': m.strftime('%Y-%m'), 'policies': None,
                    'files': 0, 'rows_read': 0, 'rows_matched': 0,
                    'last_upload_at': None, 'last_upload_by': '',
                    'last_run_id': None, 'no_statement': None}
            if m not in unknown_month:
                cell['policies'] = policies.get(key, 0)
            if read is not None:
                its = sorted((runs[r] for r in run_ids[key]),
                             key=lambda r: (r.created_at, r.pk))
                last = its[-1]
                # Files: DISTINCT names over the month's uploads (the same
                # file uploaded again is one file). Rows: the LATEST upload
                # for the insurer - its verdicts are the ones standing
                # (browser pass 2026-10-26: summing 16 re-runs read "16 files").
                names = {f.strip() for r in its
                         for f in r.original_filename.split('; ') if f.strip()}
                latest = last.mis_rows.filter(resolved_insurer_id=ins.pk)
                cell.update(
                    state=S.UPLOADED, rows_read=latest.count(),
                    rows_matched=latest.filter(
                        status=models.InsurerMisRowStatus.MATCHED).count(),
                    files=len(names) or len(its),
                    last_upload_at=last.created_at,
                    last_upload_by=_who(last.uploaded_by),
                    last_run_id=last.pk)
            elif policies.get(key, 0) > 0 or key in no_stmt:
                cell['state'] = S.PENDING
            elif m in unknown_month:
                cell['state'] = S.UNKNOWN
            else:
                cell['state'] = S.NONE
            ns = no_stmt.get(key)
            if ns is not None and cell['state'] == S.PENDING:
                cell['no_statement'] = {
                    'at': ns.created_at, 'by': _who(ns.uploaded_by),
                    'note': ns.notes,
                    'held': ns.items.filter(
                        payout_hold=True,
                        hold_state=models.HoldState.OPEN).count()}
            cells.append(cell)
        rows.append({'id': ins.pk, 'name': ins.canonical_name,
                     'layout': layouts.get(ins.pk), 'cells': cells})

    months_out = []
    for idx, m in enumerate(cols):
        states = [r['cells'][idx]['state'] for r in rows]
        months_out.append({
            'month': m.strftime('%Y-%m'),
            'consolidated': m not in unknown_month,
            'uploaded': states.count(S.UPLOADED),
            'pending': states.count(S.PENDING),
            'no_statement': sum(1 for r in rows
                                if r['cells'][idx]['no_statement']),
        })
    others = (models.Insurer.objects.filter(is_active=True)
              .exclude(pk__in=insurers).count())
    return {'month': cols[-1].strftime('%Y-%m'), 'months': months_out,
            'insurers': rows, 'others': others,
            'can_upload': recon.can_upload_mis(user)}
