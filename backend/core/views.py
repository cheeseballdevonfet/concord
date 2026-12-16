"""Core API views.

- Health: unauthenticated liveness probe (Sprint 0).
- M1 ingestion: upload -> stage -> consolidate a Business-Closure batch.
- M2 grids: upload/version rate cells; preview a policy's resolved rate.

Every write path delegates to the ingestion / grids SERVICES, which own the
validation, de-duplication and normalisation rules. The HTTP layer only
marshals input and serialises output - it never bypasses those rules. All data
endpoints stay under the project-wide IsAuthenticated default; only /health/
is AllowAny.
"""
import csv
import json
import os
from datetime import datetime

from django.core.exceptions import ValidationError as DjangoValidationError
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core import adjustments
from core import batch_retire
from core import hold_confirm
from core import premium_corrections
from core import payout_unlink
from core import hold_release
from core import permissions as core_permissions
from core import portal
from core import statement_rows
from core import statement_tracker
from core import statement_withdraw
from core import (approvals, audit, calc_runs, config_service, dashboard,
                  document_config, documents, engine, grid_catalog, grid_month_load, template_edits, grids,
                  ingestion, insurers, invoices, invoices_export, ledger,
                  models, notifications, partner_slabs, partners, payouts,
                  recon, recon_config, reports, reports_export, search,
                  serializers, users, vendor_sync,
                  recoveries)

XLSX_CONTENT_TYPE = (
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


def _build_marker():
    """WHICH BUILD IS SERVING (launch-blockers s71). Every hosted act this week
    ends with that question and a 200 answers it not at all.

    Two sources, in order, and NEITHER is guessed: the commit env var Render
    injects into the running service, then the stamp scripts/render_build.sh
    writes at build time (`git rev-parse HEAD` on the build image). When
    neither exists - local dev, or a build that predates the stamp - the value
    is the literal string 'unknown', which is the truth, not a placeholder to
    be mistaken for a version."""
    marker = (os.environ.get('RENDER_GIT_COMMIT') or '').strip()
    if not marker:
        stamp = settings.BASE_DIR / 'build_stamp.txt'
        try:
            for line in stamp.read_text(encoding='utf-8').splitlines():
                if line.startswith('commit='):
                    marker = line.split('=', 1)[1].strip()
                    break
        except OSError:
            marker = ''
    return marker[:40] or 'unknown'


class HealthView(APIView):
    """Unauthenticated liveness probe - proves URL -> DRF -> JSON wiring, and
    reports WHICH BUILD answered (the post-deploy verification the runbook's
    hosted acts depend on). No secret, no DB state - it stays AllowAny."""
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'status': 'ok', 'app': 'concord',
                         'build': _build_marker()})


def _parse_month(value):
    """'YYYY-MM' (or 'YYYY-MM-DD') -> first-of-month date, or None."""
    if not value:
        return None
    for fmt in ('%Y-%m', '%Y-%m-%d'):
        try:
            d = datetime.strptime(str(value).strip(), fmt).date()
            return d.replace(day=1)
        except ValueError:
            continue
    return None


def _parse_iso_date(value):
    """Strict 'YYYY-MM-DD' -> date, or None. Unlike _parse_month this does NOT
    coerce the day to the first of the month - a mid-month date is preserved so
    the config write path can reject it LOUDLY (calendar-month versioning)."""
    if not value:
        return None
    try:
        return datetime.strptime(str(value).strip(), '%Y-%m-%d').date()
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# M1 - ingestion
# ---------------------------------------------------------------------------

class IngestionUploadView(APIView):
    """POST an Excel file + template + cycle month -> a staged batch.
    Operations / Finance / Admin only (ingestion.CLOSURE_ROLES is the single
    source the permission matrix and the Closure screen mirror)."""
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        if not ingestion.can_close_business(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may stage a '
                           'business-closure upload.'},
                status=status.HTTP_403_FORBIDDEN)
        upload = request.FILES.get('file')
        if upload is None:
            return Response({'detail': 'No file provided (field "file").'},
                            status=status.HTTP_400_BAD_REQUEST)
        template_name = request.data.get('template')
        template = models.SourceTemplate.objects.filter(
            name=template_name).first()
        if template is None:
            return Response(
                {'detail': 'Unknown template %r.' % template_name},
                status=status.HTTP_400_BAD_REQUEST)
        cycle = _parse_month(request.data.get('cycle_month'))
        if cycle is None:
            return Response(
                {'detail': 'cycle_month is required as YYYY-MM.'},
                status=status.HTTP_400_BAD_REQUEST)

        batch = models.IngestionBatch.objects.create(
            cycle_month=cycle, source=template.source,
            source_template=template,
            original_filename=getattr(upload, 'name', '')[:500],
            uploaded_by=request.user if request.user.is_authenticated else None)
        try:
            ingestion.ingest_workbook(batch, upload)
        except Exception as exc:
            # Batch is already marked FAILED by the service; surface why.
            return Response(
                {'detail': 'Could not parse the workbook: %s' % exc,
                 'batch': serializers.IngestionBatchSerializer(batch).data},
                status=status.HTTP_400_BAD_REQUEST)
        # UPLOAD-MONTH-GUARD-1: the staged outcome says at once how the
        # file's dates sit against the month it was uploaded for, so the
        # screen's first message can name a wrong month.
        data = dict(serializers.IngestionBatchSerializer(batch).data)
        data['month_check'] = ingestion.month_check(batch)
        return Response(data, status=status.HTTP_201_CREATED)


class IngestionBatchDetailView(generics.RetrieveAPIView):
    queryset = models.IngestionBatch.objects.all()
    serializer_class = serializers.IngestionBatchDetailSerializer


class IngestionBatchListView(generics.ListAPIView):
    """U-3: the cycle's ingestion batches, newest first (the Business
    Closure screen's run list). ?cycle=YYYY-MM scopes to one payout cycle;
    a present-but-unparseable cycle returns an empty list rather than
    silently every cycle's batches (mirrors the recon run list)."""
    serializer_class = serializers.IngestionBatchSerializer

    def get_queryset(self):
        # -id breaks same-instant ties so the "newest" batch is
        # deterministic (mirrors the audit list's tie-break).
        qs = models.IngestionBatch.objects.select_related(
            'source_template').order_by('-created_at', '-id')
        raw = self.request.query_params.get('cycle')
        if raw:
            cycle = _parse_month(raw)
            qs = qs.filter(cycle_month=cycle) if cycle else qs.none()
        return qs


class SourceTemplateListView(generics.ListAPIView):
    """U-3: the ACTIVE source templates (the upload panel's template
    picker). The column map is DATA, not code - operators pick which
    layout the workbook follows; an inactive template is excluded."""
    serializer_class = serializers.SourceTemplateSerializer

    def get_queryset(self):
        return models.SourceTemplate.objects.filter(
            is_active=True).order_by('name')


class IngestionConsolidateView(APIView):
    """POST -> promote the batch's VALID rows to Policy records.
    Operations / Finance / Admin only (ingestion.CLOSURE_ROLES), and refused
    outright when the batch has nothing VALID to promote: consolidating an
    all-held batch used to flip it to CONSOLIDATED with zero policies and
    emit an INGEST_CONSOLIDATED notification - a closure that reads DONE
    while nothing closed. The UI already disabled the button; the server
    now enforces it too (deny-before-write)."""

    def post(self, request, pk):
        if not ingestion.can_close_business(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may '
                           'consolidate a business-closure batch.'},
                status=status.HTTP_403_FORBIDDEN)
        batch = models.IngestionBatch.objects.filter(pk=pk).first()
        if batch is None:
            return Response({'detail': 'No such batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        counts = batch.counts()
        if not counts.get('VALID'):
            return Response(
                {'detail': 'Nothing valid to consolidate in this batch '
                           '(%d row(s): %d error, %d held, %d duplicate). '
                           'Resolve the flagged rows and re-upload.'
                           % (counts.get('total', 0), counts.get('ERROR', 0),
                              counts.get('HELD', 0),
                              counts.get('DUPLICATE', 0))},
                status=status.HTTP_400_BAD_REQUEST)
        n = ingestion.consolidate_batch(
            batch,
            actor=request.user if request.user.is_authenticated else None)
        data = serializers.IngestionBatchSerializer(batch).data
        data['consolidated'] = n
        return Response(data)


class IngestionRetireView(APIView):
    """POST {reason} -> withdraw the upload: the batch, its staged rows, the
    policies it created and the payouts the calculation made on them
    (UPLOAD-WITHDRAW-1, -2). Finance / Admin or the uploader
    (batch_retire.can_retire). Refused in full - 409 with every blocker -
    once a person has acted on its policies or a statement checked them
    (batch_retire.blockers). A reason is required: the rows are gone
    afterwards and the audit row is the only trace."""

    def post(self, request, pk):
        batch = models.IngestionBatch.objects.filter(pk=pk).first()
        if batch is None:
            return Response({'detail': 'No such batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        # STMT-WITHDRAW-1: the uploader may withdraw their own upload too.
        if not batch_retire.can_retire(request.user, batch):
            return Response(
                {'detail': 'Only the person who uploaded it, Finance or '
                           'Admin may withdraw this upload.'},
                status=status.HTTP_403_FORBIDDEN)
        reason = str(request.data.get('reason') or '').strip()
        if not reason:
            return Response(
                {'detail': 'Say why this upload is withdrawn - the reason is '
                           'kept on the audit record, which is all that '
                           'remains of it.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            before = batch_retire.retire(batch, actor=request.user,
                                         reason=reason)
        except batch_retire.RetireRefused as exc:
            return Response(
                {'detail': 'This upload cannot be withdrawn - work has '
                           'already been done on its policies.',
                 'blockers': exc.blockers},
                status=status.HTTP_409_CONFLICT)
        return Response({'retired': True, 'batch_id': before['batch_id'],
                         'original_filename': before['original_filename'],
                         'policies': before['policies'],
                         'payouts': before['payouts'],
                         'staged_rows': before['staged_rows']})


class IngestionRowConfirmDistinctView(APIView):
    """POST {reason} -> finance's word that this held 'listed again' row
    and the earlier policy it is held against are two different policies
    (RELIST-CONFIRM-1). Finance / Admin only (ingestion.DISTINCT_ROLES - it
    frees a row to be priced). Records the fact on the EARLIER policy,
    re-checks the batch, and returns the refreshed batch detail with the
    re-check summary and what was confirmed."""

    def post(self, request, pk):
        if not ingestion.can_confirm_distinct(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may confirm that a '
                           'policy listed again is a different policy.'},
                status=status.HTTP_403_FORBIDDEN)
        row = (models.IngestionRow.objects.select_related(
            'batch', 'resolved_insurer', 'resolved_partner')
            .filter(pk=pk).first())
        if row is None:
            return Response({'detail': 'No such staged row.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            earlier, result = ingestion.confirm_distinct(
                row, request.user, request.data.get('reason'))
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        data = serializers.IngestionBatchDetailSerializer(
            row.batch, context={'request': request}).data
        data['revalidated'] = result
        data['confirmed'] = {'row_id': row.pk,
                             'source_row_number': row.source_row_number,
                             'policy_no': row.policy_no,
                             'earlier_policy_id': earlier.pk}
        return Response(data)


class IngestionRevalidateView(APIView):
    """POST -> re-run name resolution + de-dup over the batch's STAGED rows
    (master-onboarding task 3: the resolve-and-recheck loop). The held-row
    reason says "add it to the master or an alias, then re-ingest" - this IS
    the re-ingest, with no re-upload: the staged rows retain every parsed
    field, so ONLY resolution/classification re-runs (ERROR rows stay ERROR
    - a name fix cannot repair broken source data). Operations / Finance /
    Admin (ingestion.CLOSURE_ROLES - it changes what is about to become
    Policy rows; deny-before-write 403). A non-VALIDATED batch is a LOUD 400
    from the service (a CONSOLIDATED batch would desynchronise staging from
    the policies it became). Returns the full batch detail + a `revalidated`
    before->after summary."""

    def post(self, request, pk):
        if not ingestion.can_close_business(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may '
                           're-validate a business-closure batch.'},
                status=status.HTTP_403_FORBIDDEN)
        batch = models.IngestionBatch.objects.filter(pk=pk).first()
        if batch is None:
            return Response({'detail': 'No such batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            result = ingestion.revalidate_batch(
                batch,
                actor=request.user if request.user.is_authenticated
                else None)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        # Context carries the request so the refreshed payload the screen
        # swaps in still carries this user's capability flags.
        data = serializers.IngestionBatchDetailSerializer(
            batch, context={'request': request}).data
        data['revalidated'] = result
        return Response(data)


# ---------------------------------------------------------------------------
# M2 - referral grids
# ---------------------------------------------------------------------------

class GridUploadView(APIView):
    """POST {effective_month: 'YYYY-MM', cells: [...]} -> version the cells.
    A grid upload writes the RateGrid rows the engine resolves on the MONEY
    path (peer to a calc-config write), so it is Finance/Admin only - a wrong
    role is a LOUD 403 BEFORE any write (grids.GRID_UPLOAD_ROLES, the single
    source the permission matrix mirrors)."""
    parser_classes = [JSONParser]

    def post(self, request):
        if not grids.can_upload_grid(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may upload or version a '
                           'referral rate grid.'},
                status=status.HTTP_403_FORBIDDEN)
        effective = _parse_month(request.data.get('effective_month'))
        if effective is None:
            return Response(
                {'detail': 'effective_month is required as YYYY-MM.'},
                status=status.HTTP_400_BAD_REQUEST)
        cells = request.data.get('cells')
        if not isinstance(cells, list):
            return Response({'detail': '"cells" must be a list.'},
                            status=status.HTTP_400_BAD_REQUEST)
        report = grids.upload_grid(
            cells, effective,
            actor=request.user if request.user.is_authenticated else None)
        report['rejected'] = [{'row': i, 'reason': r}
                              for i, r in report['rejected']]
        return Response(report, status=status.HTTP_201_CREATED)


class GridListView(generics.ListAPIView):
    """Active rate-grid rows (archived history excluded by default)."""
    serializer_class = serializers.RateGridSerializer

    def get_queryset(self):
        qs = models.RateGrid.objects.all().order_by(
            '-effective_month', 'product', 'insurer')
        if self.request.query_params.get('include_archived') != 'true':
            qs = qs.filter(is_archived=False)
        product = self.request.query_params.get('product')
        if product:
            qs = qs.filter(product=product)
        return qs


class RateResolvePreviewView(APIView):
    """GET ?policy=<id> -> which rate the engine would apply (or its HOLD, with
    the hold CATEGORY), plus the legacy flat-table read under `legacy`.

    PAY-9 / AUD-P6-003: this docstring used to say "which grid rate the engine
    would apply" while the code read the superseded flat table - so the screen
    answered HOLD for every policy the engine actually prices."""

    def get(self, request):
        policy_id = request.query_params.get('policy')
        policy = models.Policy.objects.filter(pk=policy_id).first()
        if policy is None:
            return Response({'detail': 'policy not found (pass ?policy=<id>).'},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(grids.resolve_rate_preview(policy))


# ---------------------------------------------------------------------------
# M4 - reconciliation
# ---------------------------------------------------------------------------

class ReconciliationUploadView(APIView):
    """POST an insurer-MIS file + cycle month -> stage the MIS rows and
    reconcile them against the cycle's Master Payout scope (this cycle's
    CALCULATED/APPROVED records + every record still carried on an OPEN hold).
    DR-1c: the on-disk container is byte-sniffed by the service (real .xlsx,
    HDFC-style tab-separated-text-named-.xls, ICICI-style CSV); the view
    never trusts the filename or content type.

    s71: Operations / Finance / Admin only (recon.MIS_UPLOAD_ROLES is the
    single source the permission matrix and the import panel mirror). Staging
    an MIS cannot mint a figure but it CAN put real records on hold and stop
    a payout - deny BEFORE anything is read or written.
    """
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        if not recon.can_upload_mis(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may import an '
                           'insurer MIS.'},
                status=status.HTTP_403_FORBIDDEN)
        # RECON-MULTI-1 (s109 follow-on 14): an insurer that sends several
        # files for the month (ICICI 2, HDFC 2, Royal Sundaram 3 weekly)
        # must reconcile them as ONE run - one file per upload let each
        # file supersede the last one's verdicts (measured on hosted's copy:
        # ICICI 12 matched -> 1, Royal Sundaram 5 -> 0).
        uploads = request.FILES.getlist('file')
        upload = uploads[0] if uploads else None
        if upload is None:
            return Response({'detail': 'No file provided (field "file").'},
                            status=status.HTTP_400_BAD_REQUEST)
        cycle = _parse_month(request.data.get('cycle_month'))
        if cycle is None:
            return Response({'detail': 'cycle_month is required as YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        sheet = request.data.get('sheet_name', '') or ''
        try:
            header_row_index = int(request.data.get('header_row_index', 0) or 0)
        except (TypeError, ValueError):
            return Response({'detail': 'header_row_index must be an integer.'},
                            status=status.HTTP_400_BAD_REQUEST)
        # U-4(iii): an optional named per-insurer column mapping. Unknown /
        # inactive names are a LOUD 400 - a mistyped mapping must never
        # silently fall back to the generic header guesser.
        mapping = None
        mapping_name = (request.data.get('mapping') or '').strip()
        if mapping_name:
            mapping = models.MisColumnMapping.objects.filter(
                name=mapping_name, is_active=True).first()
            if mapping is None:
                return Response(
                    {'detail': 'Unknown or inactive column mapping %r.'
                     % mapping_name},
                    status=status.HTTP_400_BAD_REQUEST)
            # Refuter s107: the mapping being active is not enough - its
            # PINNED INSURER must be too, or rows stage VALID against a
            # master row the business has retired (a per-row insurer cell
            # naming the same insurer would ERROR as unresolved).
            if mapping.insurer_id and not mapping.insurer.is_active:
                return Response(
                    {'detail': 'Mapping %r pins deactivated insurer %r - '
                     'reactivate the insurer or retire the mapping.'
                     % (mapping_name, mapping.insurer.canonical_name)},
                    status=status.HTTP_400_BAD_REQUEST)

        if len(uploads) > 1:
            return self._multi(request, cycle, uploads, mapping)

        run = models.ReconciliationRun.objects.create(
            cycle_month=cycle,
            original_filename=getattr(upload, 'name', '')[:500],
            uploaded_by=request.user if request.user.is_authenticated else None)
        # RECON-1 stage 2: a mapping that pins an insurer scopes the run to
        # that insurer's records - per-insurer statements must not hold and
        # re-hold every other insurer's book (see recon.scope_for_run).
        records = recon.scope_for_run(cycle, mapping)
        try:
            report = recon.reconcile_workbook(
                run, upload, records, sheet_name=sheet,
                header_row_index=header_row_index, mapping=mapping)
        except Exception as exc:
            # The run is already marked FAILED by the service; surface why.
            return Response(
                {'detail': 'Could not process the insurer MIS: %s' % exc,
                 'run': serializers.ReconciliationRunSerializer(run).data},
                status=status.HTTP_400_BAD_REQUEST)
        data = serializers.ReconciliationRunSerializer(run).data
        data['report'] = report
        data['mis_errors'] = recon.mis_error_split(run)
        return Response(data, status=status.HTTP_201_CREATED)

    def _multi(self, request, cycle, uploads, mapping):
        """Several statement files of ONE insurer -> one merged run
        (recon.reconcile_statement_sources): NOT_FOUND means no row in ANY
        of the files. Needs the insurer layout (it pins the insurer and
        reads every file); a per-file sheet or header override is refused -
        with several files the layout decides."""
        if mapping is None or not mapping.insurer_id:
            return Response(
                {'detail': 'Several files reconcile together only under an '
                           'insurer layout - pick the insurer\'s layout, or '
                           'upload one file.'},
                status=status.HTTP_400_BAD_REQUEST)
        header = str(request.data.get('header_row_index', '') or '').strip()
        if (request.data.get('sheet_name') or '').strip() or header not in (
                '', '0'):
            return Response(
                {'detail': 'Sheet and header-row options apply to one file. '
                           'With several files the insurer layout decides - '
                           'clear the options and try again.'},
                status=status.HTTP_400_BAD_REQUEST)
        names = [getattr(u, 'name', '') or 'file %d' % (n + 1)
                 for n, u in enumerate(uploads)]
        run = models.ReconciliationRun.objects.create(
            cycle_month=cycle, original_filename='; '.join(names)[:500],
            uploaded_by=request.user if request.user.is_authenticated else None)
        records = recon.scope_for_run(cycle, mapping)
        try:
            report = recon.reconcile_statement_sources(
                run, [(name, u, mapping) for name, u in zip(names, uploads)],
                records)
        except Exception as exc:
            return Response(
                {'detail': 'Could not process the insurer MIS: %s' % exc,
                 'run': serializers.ReconciliationRunSerializer(run).data},
                status=status.HTTP_400_BAD_REQUEST)
        data = serializers.ReconciliationRunSerializer(run).data
        data['report'] = report
        data['mis_errors'] = recon.mis_error_split(run)
        return Response(data, status=status.HTTP_201_CREATED)


class ReconciliationRunListView(APIView):
    """Reconciliation runs, newest first. An optional ?cycle=YYYY-MM scopes to
    one payout cycle (the Reconciliation screen shows the LATEST run for the
    active cycle - the first row). Mirrors the cycle-filter pattern of the
    payout / dashboard endpoints; a present-but-unparseable cycle returns an
    empty list rather than silently every cycle's runs (a filter was intended).

    s71: the payload is an ENVELOPE, not a bare array, so it can carry
    `can_upload` - derived per request by CALLING recon.can_upload_mis (the
    ledger can_edit pattern). The import panel mirrors that flag; the upload
    endpoint stays the enforcement point. It became an envelope for exactly
    this reason: a client-side role list would be a redeclared policy.
    """

    def get(self, request):
        qs = models.ReconciliationRun.objects.all().order_by(
            '-cycle_month', '-created_at')
        raw = request.query_params.get('cycle')
        if raw:
            cycle = _parse_month(raw)
            qs = qs.filter(cycle_month=cycle) if cycle else qs.none()
        return Response({
            'results': serializers.ReconciliationRunSerializer(
                qs, many=True).data,
            'can_upload': recon.can_upload_mis(request.user),
        })


class ReconciliationRunDetailView(generics.RetrieveAPIView):
    queryset = models.ReconciliationRun.objects.all()
    serializer_class = serializers.ReconciliationRunDetailSerializer


class ReconStandingView(APIView):
    """RECON-VIEW-1 (s109 follow-on 12). GET ?cycle=YYYY-MM -> every
    record's latest reconciliation item for the cycle across all runs, the
    counts over them, how many runs the cycle has and when the last ran."""

    def get(self, request):
        cycle = _parse_month(request.query_params.get('cycle'))
        if cycle is None:
            return Response({'detail': 'cycle is required as YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        items, counts = recon.standing_items(cycle)
        runs = models.ReconciliationRun.objects.filter(cycle_month=cycle)
        last = runs.order_by('-created_at', '-id').first()
        return Response({
            'items': serializers.ReconciliationItemSerializer(
                items, many=True).data,
            'item_counts': counts,
            'runs': runs.count(),
            'last_run_at': last.created_at if last is not None else None,
        })


class StatementTrackerView(APIView):
    """STMT-TRACKER-1. GET ?month=YYYY-MM[&months=N] -> which insurers'
    statements are in, per month, up to six months ending at `month`
    (statement_tracker.tracker). Read-only; `can_upload` is the server's
    recon.can_upload_mis for this user, never a client role list."""

    def get(self, request):
        month = _parse_month(request.query_params.get('month'))
        if month is None:
            return Response({'detail': 'month is required as YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            months = int(request.query_params.get('months') or
                         statement_tracker.MAX_MONTHS)
        except (TypeError, ValueError):
            return Response({'detail': 'months must be a whole number.'},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(statement_tracker.tracker(
            month, months=months, user=request.user))


class StatementUploadsView(APIView):
    """STMT-ROWS-VIEW-1. GET ?month=YYYY-MM -> the month's statement uploads
    (and no-statement records), newest first, each with what it read
    (statement_rows.uploads_for). Read-only."""

    def get(self, request):
        month = _parse_month(request.query_params.get('month'))
        if month is None:
            return Response({'detail': 'month is required as YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        uploads = statement_rows.uploads_for(month)
        return Response({'month': month.strftime('%Y-%m'),
                         'uploads': uploads,
                         'rows': sum(u['rows'] for u in uploads)})


class StatementUploadDetailView(APIView):
    """STMT-ROWS-VIEW-1. GET -> one upload: its summary and every row with
    its result and plain reason (statement_rows.detail). Read-only."""

    def get(self, request, pk):
        run = models.ReconciliationRun.objects.filter(pk=pk).select_related(
            'uploaded_by').first()
        if run is None:
            return Response({'detail': 'No such upload.'},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(statement_rows.detail(run))


class StatementWithdrawView(APIView):
    """STMT-WITHDRAW-1. GET -> what withdrawing this statement upload (or
    no-statement record) would remove and put back, or every reason it
    cannot (statement_withdraw.outlook). POST {reason} -> withdraw it: the
    person who uploaded it, or Finance / Admin. Refused in full - 409 with
    every blocker - if work was done on its results since; nothing is
    written then."""

    def _run(self, pk):
        return models.ReconciliationRun.objects.filter(pk=pk).select_related(
            'uploaded_by').first()

    def get(self, request, pk):
        run = self._run(pk)
        if run is None:
            return Response({'detail': 'No such upload.'},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(statement_withdraw.outlook(run, request.user))

    def post(self, request, pk):
        run = self._run(pk)
        if run is None:
            return Response({'detail': 'No such upload.'},
                            status=status.HTTP_404_NOT_FOUND)
        if not statement_withdraw.can_withdraw(request.user, run):
            return Response(
                {'detail': 'Only the person who uploaded it, Finance or '
                           'Admin may withdraw this upload.'},
                status=status.HTTP_403_FORBIDDEN)
        reason = str(request.data.get('reason') or '').strip()
        if not reason:
            return Response(
                {'detail': 'Say why this upload is withdrawn - the reason is '
                           'kept on the audit record, which is all that '
                           'remains of it.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            before = statement_withdraw.withdraw(run, actor=request.user,
                                                 reason=reason)
        except statement_withdraw.WithdrawRefused as exc:
            return Response(
                {'detail': 'Something changed since this was loaded: %s '
                           'Nothing was withdrawn - close and look again.'
                           % ' '.join(exc.blockers),
                 'blockers': exc.blockers},
                status=status.HTTP_409_CONFLICT)
        return Response({'withdrawn': True, 'run_id': before['run_id'],
                         'kind': before['kind'],
                         'original_filename': before['original_filename'],
                         'rows': before['rows'].get('total', 0),
                         'records': before['records']})


class ReconNoStatementView(APIView):
    """RECON-NOSTMT-1 (s109 follow-on 12). GET ?cycle=YYYY-MM -> the
    cycle's records no reconciliation run evaluated, grouped by insurer,
    plus `can_record` (recon.can_upload_mis - the import panel's own gate).
    POST {cycle_month, insurer_id, note} -> records that the insurer sent
    no statement: its waiting records go NOT_FOUND and HELD with that
    wording, for Finance to release (or keep held). Nothing is paid by it."""

    def get(self, request):
        cycle = _parse_month(request.query_params.get('cycle'))
        if cycle is None:
            return Response({'detail': 'cycle is required as YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        rows = recon.uncovered_by_insurer(cycle)
        for row in rows:
            row['net_payable'] = str(row['net_payable'])
        return Response({'results': rows,
                         'can_record': recon.can_upload_mis(request.user)})

    def post(self, request):
        if not recon.can_upload_mis(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may record '
                           'that an insurer statement did not arrive.'},
                status=status.HTTP_403_FORBIDDEN)
        cycle = _parse_month(request.data.get('cycle_month'))
        if cycle is None:
            return Response({'detail': 'cycle_month is required as YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        insurer = models.Insurer.objects.filter(
            pk=request.data.get('insurer_id') or 0).first()
        if insurer is None:
            return Response({'detail': 'No such insurer.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            run, report = recon.record_no_statement(
                cycle, insurer, request.user, request.data.get('note', ''))
        except (ValueError, PermissionError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        data = serializers.ReconciliationRunSerializer(run).data
        data['report'] = report
        return Response(data, status=status.HTTP_201_CREATED)


class HoldQueueView(generics.ListAPIView):
    """The Pending-Payout hold queue: one row per record currently on an OPEN
    payout hold (its LATEST reconciliation), oldest first-held first - the
    carry-forward queue, aged by first_held_cycle / cycles_carried, and
    DR-1-flagged sla_aged once a hold crosses the configured SLA."""
    serializer_class = serializers.ReconciliationItemSerializer

    def get_queryset(self):
        return (models.ReconciliationItem.objects
                .filter(id__in=recon.open_hold_item_ids())
                .select_related('commission_record__policy__partner')
                .order_by('first_held_cycle', 'commission_record_id'))

    def get_serializer_context(self):
        # Read the SLA + wall-clock ONCE per response (not per row) so the
        # serializer can flag sla_aged without a query per item.
        ctx = super().get_serializer_context()
        now = timezone.now()
        ctx['now'] = now
        ctx['sla_days'] = recon_config.hold_sla_days(now.date())
        return ctx


class MisMappingListCreateView(APIView):
    """U-4(iii): GET -> every MIS column mapping (active + archived, so the
    editor can un-archive); POST {name, insurer_id?, column_map, sheet_name?,
    header_row_index?, is_active?} -> create one (audited via the service).
    Writes are role-gated (recon.MAPPING_EDIT_ROLES: Operations / Finance /
    Admin - Viewer is a LOUD 403); reads stay IsAuthenticated."""

    def get(self, request):
        qs = models.MisColumnMapping.objects.select_related(
            'insurer').order_by('name')
        return Response(
            serializers.MisColumnMappingSerializer(qs, many=True).data)

    def post(self, request):
        return _save_mapping_response(request, instance=None)


class MisMappingUpdateView(APIView):
    """U-4(iii): PATCH one mapping (audited before/after via the service)."""

    def patch(self, request, pk):
        instance = models.MisColumnMapping.objects.filter(pk=pk).first()
        if instance is None:
            return Response({'detail': 'No such column mapping.'},
                            status=status.HTTP_404_NOT_FOUND)
        return _save_mapping_response(request, instance=instance)


def _save_mapping_response(request, instance):
    if not recon.can_edit_mappings(request.user):
        return Response(
            {'detail': 'Only Operations, Finance and Admin may edit MIS '
                       'column mappings.'},
            status=status.HTTP_403_FORBIDDEN)
    data = {}
    for field in ('name', 'sheet_name'):
        if field in request.data:
            data[field] = str(request.data.get(field) or '').strip()
    if 'column_map' in request.data:
        cm = request.data.get('column_map')
        if not isinstance(cm, dict):
            return Response({'detail': 'column_map must be an object.'},
                            status=status.HTTP_400_BAD_REQUEST)
        data['column_map'] = {str(k): str(v) for k, v in cm.items()}
    if 'header_row_index' in request.data:
        try:
            hri = int(request.data.get('header_row_index') or 0)
        except (TypeError, ValueError):
            return Response({'detail': 'header_row_index must be an integer.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if hri < 0:
            return Response({'detail': 'header_row_index must be >= 0.'},
                            status=status.HTTP_400_BAD_REQUEST)
        data['header_row_index'] = hri
    if 'is_active' in request.data:
        data['is_active'] = bool(request.data.get('is_active'))
    if 'insurer_id' in request.data:
        raw = request.data.get('insurer_id')
        if raw in (None, ''):
            data['insurer'] = None
        else:
            insurer = models.Insurer.objects.filter(pk=raw).first()
            if insurer is None:
                return Response({'detail': 'No such insurer.'},
                                status=status.HTTP_400_BAD_REQUEST)
            data['insurer'] = insurer
    if instance is None:
        if not data.get('name'):
            return Response({'detail': 'name is required.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if not data.get('column_map'):
            return Response({'detail': 'column_map is required.'},
                            status=status.HTTP_400_BAD_REQUEST)
    try:
        obj = recon.save_mapping(request.user, data, instance=instance)
    except ValueError as exc:
        return Response({'detail': str(exc)},
                        status=status.HTTP_400_BAD_REQUEST)
    except IntegrityError:
        return Response({'detail': 'A mapping with that name already exists.'},
                        status=status.HTTP_400_BAD_REQUEST)
    return Response(
        serializers.MisColumnMappingSerializer(obj).data,
        status=(status.HTTP_200_OK if instance is not None
                else status.HTTP_201_CREATED))


class InsurerListView(generics.ListAPIView):
    """DR-1b read + master-onboarding create.

    GET: the ACTIVE insurer master - sources the MIS-mapping editor's
    pinned-insurer picker (any authenticated role; unchanged).
    POST {canonical_name}: create a canonical insurer (master-onboarding
    task 1b) - Operations/Finance/Admin (insurers.INSURER_EDIT_ROLES,
    single source), audited; a collision with a canonical name or an alias
    is a LOUD 400. This does NOT overturn the DR-1b rule that a picker
    never AUTO-creates an insurer: an unknown spelling in an upload is
    still HELD; what exists now is an explicit, audited human decision.
    Fail-safe by construction: a new insurer has no grid rows, so its
    policies HOLD at rate resolution - creating one can never mint a
    rate."""
    serializer_class = serializers.InsurerSerializer

    def get_queryset(self):
        return models.Insurer.objects.filter(
            is_active=True).order_by('canonical_name')

    def post(self, request):
        if not insurers.can_edit_insurers(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may add an '
                           'insurer.'},
                status=status.HTTP_403_FORBIDDEN)
        try:
            insurer = insurers.create_insurer(
                request.data.get('canonical_name'), actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(serializers.InsurerSerializer(insurer).data,
                        status=status.HTTP_201_CREATED)


class InsurerAliasCreateView(APIView):
    """Master-onboarding task 1: POST {raw_name} -> map a raw inbound
    spelling to THIS existing insurer (insurers.add_alias, audited - the
    PartnerAliasView twin). A collision - the spelling already resolves to
    a canonical insurer or an existing alias - is a LOUD 400, never a
    silent no-op (GAP-S2f). Ops/Finance/Admin (insurers.can_edit_insurers;
    a wrong role is a LOUD 403 before any write - the server is the
    enforcement point, the UI mirrors)."""

    def post(self, request, pk):
        if not insurers.can_edit_insurers(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may map an '
                           'insurer alias.'},
                status=status.HTTP_403_FORBIDDEN)
        insurer = models.Insurer.objects.filter(pk=pk).first()
        if insurer is None:
            return Response({'detail': 'No such insurer.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            alias = insurers.add_alias(
                insurer, request.data.get('raw_name'), actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(serializers.InsurerAliasSerializer(alias).data,
                        status=status.HTTP_201_CREATED)


class InsurerAliasDeleteView(APIView):
    """W-4 (s71): DELETE one insurer alias (audited; the before-snapshot IS
    the history) - the PartnerAliasDeleteView twin, which had no insurer
    counterpart, so a wrong insurer alias was unfixable anywhere in the
    product. Same Ops/Finance/Admin gate as the add."""

    def delete(self, request, pk, alias_pk):
        if not insurers.can_edit_insurers(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may edit '
                           'insurer aliases.'},
                status=status.HTTP_403_FORBIDDEN)
        alias = models.InsurerAlias.objects.filter(
            pk=alias_pk, insurer_id=pk).select_related('insurer').first()
        if alias is None:
            return Response({'detail': 'No such alias for this insurer.'},
                            status=status.HTTP_404_NOT_FOUND)
        insurers.remove_alias(alias, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReconciliationReleaseView(APIView):
    """POST {note?} -> release an OPEN held item for payout (a reviewer's
    manual approval), recording who + when (GAP-S3c accountability). RBAC:
    only Finance / Admin may release (recon.can_release - the single source);
    Operations (who imports the MIS) + Viewer are a LOUD 403, never a silent
    no-op. The role check is deny-by-default (before the item lookup)."""

    def post(self, request, pk):
        if not recon.can_release(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may release a payout hold.'},
                status=status.HTTP_403_FORBIDDEN)
        item = models.ReconciliationItem.objects.filter(pk=pk).first()
        if item is None:
            return Response({'detail': 'No such reconciliation item.'},
                            status=status.HTTP_404_NOT_FOUND)
        if item.hold_state != models.HoldState.OPEN:
            return Response(
                {'detail': 'Item is not on an open hold (state=%r).'
                 % item.hold_state},
                status=status.HTTP_400_BAD_REQUEST)
        recon.release_hold(item, request.user, request.data.get('note', ''))
        return Response(serializers.ReconciliationItemSerializer(item).data)


# ---------------------------------------------------------------------------
# M5 / M10 - approval workflow + audit
# ---------------------------------------------------------------------------

class ApprovalQueueView(generics.ListAPIView):
    """The per-step work queue: GET ?step=<ApprovalStep> -> the CALCULATED
    records awaiting action at that step. A missing/invalid step is a 400 (an
    unfiltered queue would mislead the reviewer about what is theirs to act on).
    """
    serializer_class = serializers.CommissionRecordApprovalSerializer

    def get_queryset(self):
        step = self.request.query_params.get('step')
        if step not in models.ApprovalStep.values:
            # Signalled to list() via a sentinel; DRF ListAPIView has no clean
            # pre-queryset 400 hook, so raise the DRF ValidationError (-> 400).
            from rest_framework.exceptions import ValidationError
            raise ValidationError(
                {'step': 'required as one of %s.'
                 % ', '.join(models.ApprovalStep.values)})
        # DR-5: the serializer's prior_signer / same_actor_blocked fields scan
        # each record's approval rows via approvals.prior_step_approval -
        # prefetch them (+ actor) so the queue stays flat-query at any length.
        return approvals.queue_for_step(step).prefetch_related(
            Prefetch('policy__approvals',
                     queryset=models.Approval.objects.select_related('actor')))


class ApprovalOverviewView(APIView):
    """GET -> the approval chain + per-step in-flight counts + which steps the
    CURRENT user may act on (STEP_ROLE_POLICY, read from the approvals service -
    the UI gates actions off this, never a client-side copy of the policy). A
    read-only aggregation over the in-flight records: no money, no write, no
    seam touched. Stays behind the IsAuthenticated default."""

    def get(self, request):
        return Response(approvals.overview(request.user))


class ApprovalSubmitView(APIView):
    """POST -> enqueue a CALCULATED record into the chain at the first step.
    Refuses a HOLD / terminal / already-queued record (approvals.enqueue)."""

    def post(self, request, pk):
        record = models.CommissionRecord.objects.filter(pk=pk).first()
        if record is None:
            return Response({'detail': 'No such commission record.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            approvals.enqueue(record, actor=request.user)
        except approvals.NotAuthorized as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_403_FORBIDDEN)
        except approvals.ApprovalError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(
            serializers.CommissionRecordApprovalSerializer(
                record, context={'request': request}).data,
            status=status.HTTP_200_OK)


class ApprovalHistoryView(generics.ListAPIView):
    """GET -> the record's full approval history (M10), oldest first."""
    serializer_class = serializers.ApprovalSerializer

    def get_queryset(self):
        record = models.CommissionRecord.objects.filter(
            pk=self.kwargs['pk']).select_related('policy').first()
        if record is None:
            return models.Approval.objects.none()
        return approvals.history_for_record(record)


class ApprovalDecideView(APIView):
    """POST {decision, comment?, edits?} -> apply one approval decision as
    request.user. RBAC is enforced in the service (STEP_ROLE_POLICY): a role not
    permitted at the current step is a 403, as is an APPROVE by the human who
    signed the prior stage (the DR-5/D-3 same-actor guard); a bad transition /
    invalid edit is a 400 - never a silent no-op."""

    def post(self, request, pk):
        record = models.CommissionRecord.objects.filter(
            pk=pk).select_related('policy').first()
        if record is None:
            return Response({'detail': 'No such commission record.'},
                            status=status.HTTP_404_NOT_FOUND)
        decision = request.data.get('decision')
        try:
            record, approval = approvals.decide(
                record, request.user, decision,
                comment=request.data.get('comment', ''),
                edits=request.data.get('edits'))
        except approvals.NotAuthorized as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_403_FORBIDDEN)
        except approvals.ApprovalError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        data = serializers.CommissionRecordApprovalSerializer(
            record, context={'request': request}).data
        data['approval'] = serializers.ApprovalSerializer(approval).data
        return Response(data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# M3 output - Master Payout sheet (spec screen 5, the primary workspace).
# READ-ONLY over the engine's already-computed CommissionRecords: it lists the
# cycle's rows with their computed figures + a composite display status, and
# serves one record's full derivation / reconciliation / audit trail for the
# drawer. It RECOMPUTES NOTHING and does not import engine.py (seam (a)); a HELD
# record's money is served as null (the UI shows a dash + reason, never a guess).
# ---------------------------------------------------------------------------

class PayoutListView(APIView):
    """GET ?cycle=YYYY-MM[&status=all|reconciled|hold|mismatch] -> the cycle's
    Master Payout rows + live per-status counts (over the FULL cycle scope, so
    the segmented filter counts never shrink when a filter is applied). An
    unknown status is a loud 400 (a silently-unfiltered sheet would mislead the
    reviewer about what is on hold)."""

    def get(self, request):
        cycle = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        records = list(payouts.scope_for_cycle(cycle))

        counts = {'all': len(records), payouts.RECONCILED: 0, payouts.HOLD: 0,
                  payouts.MISMATCH: 0, payouts.PENDING: 0,
                  payouts.CALCULATED: 0}
        by_id = {}
        for r in records:
            ds = payouts.display_status(r)
            by_id[r.id] = ds
            counts[ds] = counts.get(ds, 0) + 1

        status_filter = request.query_params.get('status')
        if status_filter and status_filter != 'all':
            if status_filter not in payouts.FILTER_SEGMENTS:
                return Response(
                    {'detail': 'status must be one of %s.'
                     % ', '.join(payouts.FILTER_SEGMENTS)},
                    status=status.HTTP_400_BAD_REQUEST)
            records = [r for r in records if by_id[r.id] == status_filter]

        return Response({
            'cycle': cycle.strftime('%Y-%m'),
            'counts': counts,
            # Role-aware, derived per request by CALLING the imported gate
            # (the ledger can_edit pattern) - the screen mirrors this flag,
            # the run view stays the enforcement point.
            'can_run_calc': calc_runs.can_run_calc(request.user),
            # s71 LAUNCH-BLOCKERS: may THIS user send a record for approval?
            # Derived by calling approvals.can_act for the FIRST chain step -
            # never a redeclared role list, and never "Finance can do
            # anything": the first step is the Operations check, so Finance
            # legitimately sees false here while owning the later stages.
            # An unauthenticated request can never submit.
            'can_submit': bool(
                getattr(request.user, 'is_authenticated', False)
                and approvals.can_act(getattr(request.user, 'role', None),
                                      models.APPROVAL_CHAIN[0])),
            'results': serializers.PayoutRowSerializer(records, many=True).data,
        })


class PayoutRunView(APIView):
    """POST /payouts/run/?cycle=YYYY-MM -> compute the cycle's commission
    records (the DR-2 calc-run site) and return what the run did.

    Finance/Admin only (a wrong role is a LOUD 403, deny-before-write). A
    non-first-of-month cycle is a LOUD 400. Records that are approved,
    rejected, mid-approval, already batched, or carrying verified
    reconciliation evidence are NEVER touched - the summary counts them by
    reason. The engine is the only thing that decides a figure."""

    def post(self, request):
        if not calc_runs.can_run_calc(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may run the '
                           'calculation.'},
                status=status.HTTP_403_FORBIDDEN)
        cycle = _parse_month(request.query_params.get('cycle'))
        if cycle is None:
            return Response(
                {'detail': 'cycle is required as YYYY-MM.'},
                status=status.HTTP_400_BAD_REQUEST)
        # A non-dict body (a bare JSON string / list) must be a LOUD 400, not
        # a 500 - the note is optional, the shape is not guessed.
        payload = request.data if isinstance(request.data, dict) else None
        if request.data and payload is None:
            return Response(
                {'detail': 'Request body must be a JSON object.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            summary = calc_runs.run_cycle(
                cycle, actor=request.user,
                note=str((payload or {}).get('note', ''))[:200])
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(summary.as_dict())


class PayoutDetailView(APIView):
    """GET -> one commission record's full explainability payload (derivation
    snapshots + reconciliation summary + real audit timeline) for the drawer."""

    def get(self, request, pk):
        record = (models.CommissionRecord.objects
                  .filter(pk=pk)
                  .select_related('policy', 'policy__partner', 'rate_grid')
                  .prefetch_related('reconciliations')
                  .first())
        if record is None:
            return Response({'detail': 'No such commission record.'},
                            status=status.HTTP_404_NOT_FOUND)
        data = dict(serializers.PayoutDetailSerializer(record).data)
        # REC-1: the drawer offers "Record cancellation" only to the closure
        # write tier (the server re-enforces at the POST). Role-locked
        # controls are ABSENT, never disabled - so the payload says.
        data['can_record_cancellation'] = recoveries.can_record(request.user)
        # HOLD-CONFIRM-1: what this held record can be confirmed as, for
        # this user (empty outside the money tier).
        data['hold_confirm'] = hold_confirm.outlook(record, request.user)
        # PREM-FIX-SCREEN: whether this user may correct the policy's base.
        data['premium_correction'] = premium_corrections.outlook(
            record, request.user)
        # PAYOUT-UNLINK-SCREEN: whether this user may take the record out
        # of the payout it is in, and why not right now.
        data['payout_unlink'] = payout_unlink.outlook(record, request.user)
        # REL-DRAWER-1: the drawer showed an open reconciliation hold
        # with no way out - release lived only on the Reconcile hold
        # queue. The same audited act (recon.release_hold, Finance /
        # Admin) is now offered where the hold is read, and so is
        # sending the record for approval (approvals.enqueue). Absent,
        # never disabled, for a user who may not; the POSTs re-check.
        item = payouts.latest_reconciliation(record)
        data['recon_release'] = (
            {'item_id': item.pk}
            if item is not None
            and item.hold_state == models.HoldState.OPEN
            and recon.can_release(request.user) else None)
        data['can_send_for_approval'] = bool(
            record.status == models.CommissionStatus.CALCULATED
            and not record.current_step
            and getattr(request.user, 'is_authenticated', False)
            and approvals.can_act(getattr(request.user, 'role', None),
                                  models.APPROVAL_CHAIN[0]))
        return Response(data)


class PayoutCorrectPremiumView(APIView):
    """POST /payouts/<pk>/correct-premium/ {net_premium?, od_amount?, reason}
    -> PREM-FIX-SCREEN: the record's policy base corrected, audited
    (premium_corrections.correct_premium - the command's own act). The
    record goes on HOLD; the next calculation run prices it on the
    corrected base. Finance / Admin."""

    def post(self, request, pk):
        if not premium_corrections.can_correct(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may correct a premium.'},
                status=status.HTTP_403_FORBIDDEN)
        record = (models.CommissionRecord.objects
                  .select_related('policy').filter(pk=pk).first())
        if record is None:
            return Response({'detail': 'No such commission record.'},
                            status=status.HTTP_404_NOT_FOUND)
        data = request.data if isinstance(request.data, dict) else {}
        changes = {f: data[f] for f in premium_corrections.CORRECTABLE
                   if data.get(f) not in (None, '')}
        try:
            with transaction.atomic():
                result = premium_corrections.correct_premium(
                    record.policy, changes, data.get('reason', ''),
                    actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'record_id': record.pk,
            'changed': {f: {'from': str(c['from']) if c['from'] is not None
                            else None, 'to': str(c['to'])}
                        for f, c in result['changed'].items()},
            'message': ('Corrected. The record is on hold until the next '
                        'calculation run prices it on the corrected base.'
                        if result['record_held'] else 'Corrected.')})


class PayoutUnlinkView(APIView):
    """POST /payouts/<pk>/unlink/ {reason} -> PAYOUT-UNLINK-SCREEN: the
    record taken out of the generated payout it is in, audited
    (invoices.unlink_member). The payout then drifts and must be generated
    again before it can be staged. Finance / Admin (the generate tier)."""

    def post(self, request, pk):
        if not payout_unlink.can_unlink(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may take a record out of '
                           'a payout.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            with transaction.atomic():
                batch_id = payout_unlink.unlink(
                    pk, data.get('reason', ''), actor=request.user)
        except LookupError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'record_id': pk,
            'batch_id': batch_id,
            'message': ('Taken out of payout %s. Correct the record now; '
                        'then generate the payout again - it cannot be '
                        'staged until it is.' % batch_id)})


class PayoutHoldConfirmView(APIView):
    """POST /payouts/<pk>/confirm-hold/ {kind, reason} -> the fact behind a
    hold recorded on the policy (HOLD-CONFIRM-1). Prices nothing: the next
    calculation run lifts the hold."""

    def post(self, request, pk):
        if not hold_confirm.can_confirm(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may confirm a hold.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            result = hold_confirm.confirm(
                pk, data.get('kind'), request.user, data.get('reason'),
                term=data.get('term'))
        except KeyError:
            return Response({'detail': 'No such commission record.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


# ---------------------------------------------------------------------------
# Renewal holds (REL-1) - who meets the 30%, and the release of the held half.
# Reads are the measurement (core.partner_period) shaped by core.hold_release;
# the one write is hold_release.release. Nothing here computes a share or a
# payout.
# ---------------------------------------------------------------------------

def _renewal_month(request, source=None):
    value = (source or {}).get('month') if source is not None \
        else request.query_params.get('month')
    return _parse_month(value) or timezone.now().date().replace(day=1)


class RenewalHoldsView(APIView):
    """GET /payouts/renewal-holds/?month=YYYY-MM -> the page: the periods,
    the summary strip, the filter counts and one row per partner."""

    def get(self, request):
        return Response(hold_release.overview(_renewal_month(request),
                                              request.user))


class RenewalHoldDetailView(APIView):
    """GET /payouts/renewal-holds/<partner_id>/?month=YYYY-MM -> the drawer:
    the two tests, the held records, what a release would pay."""

    def get(self, request, partner_id):
        try:
            return Response(hold_release.detail(
                partner_id, _renewal_month(request), request.user))
        except KeyError:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)


class RenewalHoldReleaseView(APIView):
    """POST /payouts/renewal-holds/release/ {partner_id, month, note, expect}
    -> release ONE partner's held half. Finance / Admin; the server tests the
    30% again and re-reads the held rows under a lock before it writes."""

    def post(self, request):
        if not hold_release.can_release(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may release a held '
                           'payout.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            partner_id = int(data.get('partner_id'))
        except (TypeError, ValueError):
            return Response({'detail': 'partner_id is required.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            result = hold_release.release(
                partner_id, _renewal_month(request, data), request.user,
                data.get('note'), expect=str(data.get('expect') or ''))
        except hold_release.NotAllowed as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_403_FORBIDDEN)
        except KeyError:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        except hold_release.ReleaseRefused as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


# ---------------------------------------------------------------------------
# Dashboard (spec UI_STRUCTURE screen 2) - READ-ONLY AGGREGATION over the
# engine's already-computed CommissionRecords + their reconciliation + approval
# state. It only COUNTS and SUMS (core.dashboard); it recomputes NO money and
# does not import engine.py (seam (a) untouched). A held / motor figure is never
# folded into a payable total - it rolls up as an on-hold count (NO SILENT WRONG
# PAYOUT); trends against a missing prior cycle come back null, never fabricated.
# ---------------------------------------------------------------------------

class DashboardView(APIView):
    """GET ?cycle=YYYY-MM -> the cycle's month-at-a-glance aggregate (KPIs +
    prior-cycle trends + charts + needs-attention). Defaults to the current month
    when no cycle is given. Stays behind the IsAuthenticated default."""

    def get(self, request):
        cycle = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        return Response(dashboard.build_dashboard(cycle))


class CyclesView(APIView):
    """OPEN-ON-MONTH-1: GET -> {latest, months}, the payout cycles that
    hold a book (dashboard.data_cycles). The shell opens on `latest`.
    Month labels only, no figures. Internal logins only (the project's
    InternalSurface default)."""

    def get(self, request):
        return Response(dashboard.data_cycles())


# ---------------------------------------------------------------------------
# Session auth (S6 UI substrate) - the front-end needs an authenticated
# session to reach the deny-by-default API + a role for the role-gated shell.
# Session login only; no seam touched (no calc, no send, no real data).
# ---------------------------------------------------------------------------

def _user_payload(user):
    """The minimal identity the shell renders (avatar name + role gate)."""
    return {
        'id': user.id,
        'username': user.username,
        'name': user.get_full_name() or user.username,
        'email': user.email,
        'role': user.role,
        'role_label': models.Role(user.role).label,
        # PARTNER-PORTAL-1: the SPA routes a linked partner login to the
        # portal; the server stays the enforcement point either way.
        'partner_id': user.partner_id,
        'partner_name': (user.partner.name if user.partner_id else None),
        # HIER-1: a team member's login routes to its own pages.
        'member_id': user.member_id,
        'member_code': (user.member.code if user.member_id else None),
    }


# ---------------------------------------------------------------------------
# PARTNER-PORTAL-1: the partner-facing endpoints (PortalSurface only) + the
# ops side of the request queue. Every read is keyed on the LOGIN's own
# linked partner - a portal account cannot name another partner.
# ---------------------------------------------------------------------------

class PortalSummaryView(APIView):
    """GET -> the linked partner's own overview (portal.summary)."""
    permission_classes = [core_permissions.PortalSurface]

    def get(self, request):
        return Response(portal.summary(request.user.partner))


class PortalDocumentView(APIView):
    """GET ?cycle=&doc=<mis|invoice|signed> -> the FROZEN document prepared
    for this partner's cycle. 404 with the reason while nothing exists."""
    permission_classes = [core_permissions.PortalSurface]

    def get(self, request):
        cycle = _parse_month(request.query_params.get('cycle'))
        if cycle is None:
            return Response({'detail': 'Pass ?cycle=YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            doc = portal.statement_document(
                request.user.partner, cycle,
                request.query_params.get('doc') or 'mis')
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_404_NOT_FOUND)
        resp = HttpResponse(documents.load(doc),
                            content_type=doc.content_type or
                            'application/octet-stream')
        resp['Content-Disposition'] = (
            'attachment; filename="%s"' % doc.original_filename)
        return resp


class PortalAdjustmentsView(APIView):
    """GET -> the partner's RELEASED adjustment lines + their own tickets."""
    permission_classes = [core_permissions.PortalSurface]

    def get(self, request):
        partner = request.user.partner
        return Response({
            'adjustments': portal.adjustments_for(partner),
            'tickets': portal.tickets_for(partner),
        })


class PortalTicketView(APIView):
    """POST {subject, body, linked_policy_no?} -> raise an adjustment
    REQUEST (words only; audited; ops answers it)."""
    permission_classes = [core_permissions.PortalSurface]

    def post(self, request):
        try:
            row = portal.raise_ticket(
                request.user.partner, request.user,
                request.data.get('subject'), request.data.get('body'),
                request.data.get('linked_policy_no') or '')
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row, status=status.HTTP_201_CREATED)


class AdjustmentTicketListView(APIView):
    """GET -> the partner-request queue for ops (open first), with the
    caller's answer capability mirrored (portal.can_resolve_tickets)."""

    def get(self, request):
        return Response({
            'rows': portal.tickets_for_ops(),
            'can_resolve': portal.can_resolve_tickets(request.user),
        })


class AdjustmentTicketResolveView(APIView):
    """POST {action: resolve|decline, note} -> answer a partner request.
    The note is mandatory - the partner reads it verbatim."""

    def post(self, request, pk):
        action = str(request.data.get('action') or '').strip().lower()
        if action not in ('resolve', 'decline'):
            return Response(
                {'detail': "Pass action 'resolve' or 'decline'."},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            row = portal.resolve_ticket(
                pk, request.user, action == 'resolve',
                request.data.get('note'))
        except PermissionError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_403_FORBIDDEN)
        except KeyError:
            return Response({'detail': 'No such request.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row)


@method_decorator(ensure_csrf_cookie, name='dispatch')
class AuthMeView(APIView):
    """GET -> the current user (or an anonymous marker). AllowAny so the SPA
    can boot and decide login-vs-shell; also seeds the CSRF cookie the
    authenticated write endpoints require."""
    permission_classes = [AllowAny]

    def get(self, request):
        if request.user.is_authenticated:
            return Response({'authenticated': True,
                             'user': _user_payload(request.user)})
        return Response({'authenticated': False, 'user': None})


class AuthLoginView(APIView):
    """POST {username, password} -> open a session. Accepts an email in the
    username field (falls back to an email lookup). Bad creds are a loud 400,
    never a silent partial login. HOSTED-REAL (s67): rate-limited per IP
    (settings DEFAULT_THROTTLE_RATES['login']) - the only unauthenticated
    write surface must not offer an unbounded guess budget."""
    permission_classes = [AllowAny]
    parser_classes = [JSONParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        username = (request.data.get('username')
                    or request.data.get('email') or '').strip()
        password = request.data.get('password') or ''
        if not username or not password:
            return Response(
                {'detail': 'Username and password are both required.'},
                status=status.HTTP_400_BAD_REQUEST)
        user = authenticate(request, username=username, password=password)
        if user is None:
            # Allow login by email address (username is the canonical field).
            match = models.User.objects.filter(email__iexact=username).first()
            if match is not None:
                user = authenticate(request, username=match.username,
                                    password=password)
        if user is None:
            return Response({'detail': 'Invalid username or password.'},
                            status=status.HTTP_400_BAD_REQUEST)
        login(request, user)
        return Response({'authenticated': True,
                         'user': _user_payload(user)})


class AuthLogoutView(APIView):
    """POST -> end the session. Requires an authenticated session (so DRF
    enforces CSRF via the cookie the SPA echoes in X-CSRFToken)."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({'authenticated': False, 'user': None})


# ---------------------------------------------------------------------------
# Calculation config (read-only) - the versioned GST / TDS / tier percentages
# the UI DISPLAYS (Rate Grids formula strip + tier meters, "config not code").
# Reads the blessed engine's resolver; a missing value is surfaced as null,
# never a fabricated default (HOLD-not-guess). Engine untouched (read-only).
# ---------------------------------------------------------------------------

class ConfigView(APIView):
    """GET ?cycle=YYYY-MM -> the active calc config effective on-or-before that
    cycle (default: the current month). Percentages are strings to preserve
    exact decimals; null = no active row (surfaced, never defaulted)."""

    def get(self, request):
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        cfg = engine.resolve_config(as_of)

        def pct(value):
            return None if value is None else str(value)

        # No 'tiers' block: the partner tier is baked into the per-partner-type
        # grid rate (session-20 candidate re-bless), so there is no separate
        # tier percentage to display - showing one would be false provenance.
        return Response({
            'cycle': as_of.strftime('%Y-%m'),
            'gst_pct': pct(cfg.gst_pct),
            'renewal_hold_pct': pct(cfg.renewal_hold_pct),
            'tds': [
                {'key': b, 'label': models.TdsBasis(b).label,
                 'pct': pct(cfg.tds_pct.get(b))}
                for b in models.TdsBasis.values],
        })


# ---------------------------------------------------------------------------
# Calculation Config screen (U-6, spec screen 14) - the ROW-LEVEL versioned
# history (all versions + qualifiers, for the timeline/diff) + an append-only,
# audited write. The existing /api/config/ serves the single resolved snapshot
# and stays as-is. Viewing is IsAuthenticated (a Configure reference screen,
# like Rate Grids); the WRITE is Finance/Admin-gated (config_service single
# source). Engine untouched - this edits the DATA it reads via resolve_config.
# ---------------------------------------------------------------------------

def _calc_config_payload(user, as_of):
    """The Calc Config screen's read payload: the engine-resolved snapshot for
    `as_of` (authoritative "what the engine uses"), the full grouped version
    history, edit permission, and the read-only motor basis matrix. Shared by
    the history GET and the post-append response (one round-trip refresh)."""
    cfg = engine.resolve_config(as_of)

    def pct(value):
        return None if value is None else str(value)

    return {
        'cycle': as_of.strftime('%Y-%m'),
        'resolved': {
            'gst_pct': pct(cfg.gst_pct),
            'renewal_hold_pct': pct(cfg.renewal_hold_pct),
            'tds': [{'key': b, 'label': models.TdsBasis(b).label,
                     'pct': pct(cfg.tds_pct.get(b))}
                    for b in models.TdsBasis.values],
        },
        'can_edit': config_service.can_edit_config(user),
        'groups': config_service.history(as_of),
        'motor_basis': config_service.motor_matrix(as_of),
    }


class CalcConfigHistoryView(APIView):
    """GET ?cycle=YYYY-MM -> the versioned calc-config timelines + the resolved
    snapshot + the read-only motor basis matrix. Read-only; recomputes no money
    (the resolved block reads engine.resolve_config, engine byte-identical)."""

    def get(self, request):
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        return Response(_calc_config_payload(request.user, as_of))


class CalcConfigAppendView(APIView):
    """POST {key, qualifier, value, effective_month, note} -> append a new
    effective-dated calc-config version (append-only; never edits in place; an
    existing active row at the same key+month is superseded/archived). Finance/
    Admin only - a wrong role is a LOUD 403 BEFORE any write. Validated at entry
    (GAP-S1f qualifier, GAP-S1e <=2dp, non-negative, first-of-month); a bad
    input is a LOUD 400 (never a silent accept that HOLDs at calc). Audited
    (calc_config_created, before->after). Returns the refreshed payload so the
    screen updates in one round-trip. SYNTHETIC/dev config only."""

    def post(self, request):
        if not config_service.can_edit_config(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may change a calculation '
                           'config value.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data
        effective_month = _parse_iso_date(data.get('effective_month'))
        if effective_month is None:
            return Response(
                {'detail': 'effective_month must be a date (YYYY-MM-DD, the '
                           'first of the month).'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            config_service.append_config(
                key=data.get('key', ''),
                qualifier=data.get('qualifier', ''),
                value=data.get('value'),
                effective_month=effective_month,
                actor=request.user,
                note=str(data.get('note') or '').strip())
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        return Response(_calc_config_payload(request.user, as_of),
                        status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Global search (U-1(iv), UI_STRUCTURE global shell) - READ-ONLY lookup over
# policy-no / partner / insurer for the top bar. No write, no money, no
# engine import (core.search). Stays behind the IsAuthenticated default.
# ---------------------------------------------------------------------------

class AuditLogExportView(APIView):
    """U-4(v): GET -> the CURRENT FILTERS' audit rows as a CSV download.
    K-2 (omnibus kickoff, user-confirmed): a user-initiated download of
    SYNTHETIC/internal data is an internal artifact, NOT a seam-(b) send -
    nothing is dispatched anywhere. Same deny-by-default Admin/Finance
    gate + filter semantics as the list view. The export is capped: an
    over-cap result is a LOUD 400 asking for a narrower filter, never a
    silently truncated file that reads as complete."""

    EXPORT_MAX = 50000

    def get(self, request):
        if not audit.can_view(request.user):
            return Response(
                {'detail': 'Only Admin and Finance may export the audit log.'},
                status=status.HTTP_403_FORBIDDEN)
        qs = (models.AuditLog.objects.select_related('actor')
              .order_by('-timestamp', '-id'))
        try:
            qs = audit.apply_filters(qs, request.query_params)
        except ValueError:
            return Response(
                {'detail': 'since / until must be dates (YYYY-MM-DD).'},
                status=status.HTTP_400_BAD_REQUEST)
        total = qs.count()
        if total > self.EXPORT_MAX:
            return Response(
                {'detail': 'This filter matches %d rows - more than the '
                           '%d-row export cap. Narrow the date range or '
                           'filters and export again.'
                 % (total, self.EXPORT_MAX)},
                status=status.HTTP_400_BAD_REQUEST)
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = (
            'attachment; filename="concord-audit-log.csv"')
        writer = csv.writer(resp)
        writer.writerow(['timestamp', 'actor', 'action', 'entity_type',
                         'entity_id', 'before_values', 'after_values'])
        for row in qs.iterator():
            writer.writerow([
                row.timestamp.isoformat(),
                row.actor.username if row.actor else 'system',
                row.action, row.entity_type, row.entity_id,
                json.dumps(row.before_values) if row.before_values is not None else '',
                json.dumps(row.after_values) if row.after_values is not None else '',
            ])
        return resp


# ---------------------------------------------------------------------------
# OPERABILITY-1 slice A (s107 follow-on 20): the two config stores whose
# audited services had NO API above them. Same stack as CalcConfig: role gate
# FIRST (LOUD 403 before any parse), entry validation in the service (ValueError
# -> 400), append-only write + AuditLog in the service, refreshed payload back.
# ---------------------------------------------------------------------------

def _recon_config_payload(user, as_of):
    return {
        'cycle': as_of.strftime('%Y-%m'),
        'resolved': recon_config.resolved(as_of),
        'can_edit': recon_config.can_edit_recon_config(user),
        'groups': recon_config.history(as_of),
    }


class ReconConfigView(APIView):
    """GET ?cycle=YYYY-MM -> the reconciliation thresholds (premium-match
    tolerance, hold-aging SLA): the values in force (default or configured)
    plus every version. Read-only; touches no payout figure."""

    def get(self, request):
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        return Response(_recon_config_payload(request.user, as_of))


class ReconConfigAppendView(APIView):
    """POST {key, value, effective_month, note} -> append a new effective-dated
    reconciliation threshold (append-only; a later month supersedes at resolve
    time). Finance/Admin only - LOUD 403 before any write; a bad key / negative
    value / bad date is a LOUD 400. Audited (recon_config_created)."""

    def post(self, request):
        if not recon_config.can_edit_recon_config(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may change a reconciliation '
                           'threshold.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data
        effective_month = _parse_iso_date(data.get('effective_month'))
        if effective_month is None or effective_month.day != 1:
            return Response(
                {'detail': 'effective_month must be a date (YYYY-MM-DD), the '
                           'first of the month.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            recon_config.append_config(
                key=data.get('key', ''), value=data.get('value'),
                effective_month=effective_month, actor=request.user,
                note=str(data.get('note') or '').strip())
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or effective_month)
        return Response(_recon_config_payload(request.user, as_of),
                        status=status.HTTP_201_CREATED)


def _document_config_payload(user, as_of):
    return {
        'cycle': as_of.strftime('%Y-%m'),
        'resolved': document_config.resolved(as_of),
        'can_edit': document_config.can_edit_document_config(user),
        'groups': document_config.history(as_of),
    }


class DocumentConfigView(APIView):
    """GET ?cycle=YYYY-MM -> what outbound documents PRINT (entity name, GST
    state, SAC, payment terms): the values in force with on_record flags -
    an unset key is stated as unset, exactly as the document prints its LOUD
    marker - plus every version."""

    def get(self, request):
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        return Response(_document_config_payload(request.user, as_of))


class DocumentConfigAppendView(APIView):
    """POST {key, value, effective_month, note} -> append a new effective-dated
    document-config value (append-only). Finance/Admin only - LOUD 403 before
    any write; an unknown key, blank value, unknown state code or bad date is
    a LOUD 400 (document_config.append_config validates at entry). Audited
    (document_config_created)."""

    def post(self, request):
        if not document_config.can_edit_document_config(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may change what the '
                           'documents print.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data
        effective_month = _parse_iso_date(data.get('effective_month'))
        if effective_month is None or effective_month.day != 1:
            return Response(
                {'detail': 'effective_month must be a date (YYYY-MM-DD), the '
                           'first of the month.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            document_config.append_config(
                key=data.get('key', ''), value=data.get('value'),
                effective_month=effective_month, actor=request.user,
                note=str(data.get('note') or '').strip())
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or effective_month)
        return Response(_document_config_payload(request.user, as_of),
                        status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# OPERABILITY-1 slice B (s107 follow-on 20): the grid the ENGINE prices from,
# READ-ONLY. IsAuthenticated (the project default for reads); no write route
# exists here on purpose - loading/activating stay the audited CLI acts until
# slice C surfaces them behind their own staged confirms.
# ---------------------------------------------------------------------------

class GridCatalogView(APIView):
    """GET ?cycle=YYYY-MM -> every dimensional grid version (the resolving one
    per product x slab flagged by the resolver's own rule), the declared
    dimensions, the month's band schemes and membership tables, and the
    motor basis matrix. Read-only."""

    def get(self, request):
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        return Response(grid_catalog.catalog(as_of))


class GridVersionDetailView(APIView):
    """GET ?cycle=YYYY-MM -> one version with its cells (key, DISPLAYED rate,
    basis, specificity; archived cells after the live ones). Read-only."""

    def get(self, request, pk):
        as_of = (_parse_month(request.query_params.get('cycle'))
                 or timezone.now().date().replace(day=1))
        row = grid_catalog.version_detail(pk, as_of)
        if row is None:
            return Response({'detail': 'No such grid version.'},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(row)


# ---------------------------------------------------------------------------
# OPERABILITY-1 slice C (s107 follow-on 22): the month load as a STAGED
# surface. Role gate FIRST (LOUD 403 before any lookup or parse), service
# validation -> 400 with `detail`, every act audited by the service; the
# grid tables are written only through the loader's own persist/activate.
# ---------------------------------------------------------------------------

# A URL <int:pk> is an unbounded Python int; a value past 64 bits blows
# up in the database driver (OverflowError on sqlite, DataError on
# postgres) - neither of which DRF turns into a response. A pk no row
# can have is simply not found.
_MAX_PK = 2 ** 63 - 1


def _findable_pk(pk):
    return isinstance(pk, int) and 0 <= pk <= _MAX_PK


def _grid_load_or_404(pk):
    # The pinned workbook is DEFERRED: only the DRAFT step reads it, and it
    # fetches the bytes itself.
    if not _findable_pk(pk):
        return None
    return (models.GridLoadBatch.objects
            .defer('book_blob')
            .select_related('slab', 'created_by', 'drafted_by',
                            'activated_by', 'closed_by')
            .filter(pk=pk).first())


def _flag(value):
    return str(value).strip().lower() in ('1', 'true', 'yes', 'on')


class GridLoadListView(APIView):
    """GET -> the declared shapes, the caller's capability flags and every
    batch newest first. POST multipart {file, shape, effective_month
    (YYYY-MM), note} -> STAGE: parse + lint against the shape, write
    nothing to the grid tables, return the batch (LINTED or REFUSED).
    A shape that reads one grid from several files takes them as file,
    file_2, file_3 ... in the order the shape lists its files.
    Operations / Finance / Admin (grid_month_load.GRID_LOAD_STAGE_ROLES)."""
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        return Response(grid_month_load.index(request.user))

    def post(self, request):
        if not grid_month_load.can_stage_grid_load(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may stage a '
                           'month load.'},
                status=status.HTTP_403_FORBIDDEN)
        upload = request.FILES.get('file')
        if upload is None:
            return Response({'detail': 'No file provided (field "file").'},
                            status=status.HTTP_400_BAD_REQUEST)
        # The size gate runs BEFORE the bytes are read into memory, and the
        # read itself is capped (a lying Content-Length cannot pull more).
        cap = grid_month_load.MAX_BOOK_BYTES
        uploads = [upload]
        for n in range(2, grid_month_load.MAX_FILES + 1):
            more = request.FILES.get('file_%d' % n)
            if more is None:
                break
            uploads.append(more)
        for one in uploads:
            declared = getattr(one, 'size', None)
            if declared is not None and declared > cap:
                return Response(
                    {'detail': 'the upload is %d bytes; a rate book is far '
                               'under the %d-byte limit - is this the right '
                               'file?' % (declared, cap)},
                    status=status.HTTP_400_BAD_REQUEST)
        month = _parse_month(request.data.get('effective_month'))
        if month is None:
            return Response(
                {'detail': 'effective_month is required as YYYY-MM.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            batch = grid_month_load.stage(
                upload.read(cap + 1), getattr(upload, 'name', ''),
                str(request.data.get('shape') or ''), month,
                request.data.get('note'), actor=request.user,
                extra=[(one.read(cap + 1), getattr(one, 'name', ''))
                       for one in uploads[1:]])
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(grid_month_load.batch_detail(batch, request.user),
                        status=status.HTTP_201_CREATED)


class GridLoadDetailView(APIView):
    """GET -> one batch with the lint report the reviewer saw and the
    versions it persisted. Read-only, every role."""

    def get(self, request, pk):
        batch = _grid_load_or_404(pk)
        if batch is None:
            return Response({'detail': 'No such grid load.'},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(grid_month_load.batch_detail(batch, request.user))


class GridLoadDraftView(APIView):
    """POST -> the DRAFT load of a LINTED batch (re-parses the pinned
    bytes; the loader persists DRAFT versions). Operations / Finance /
    Admin."""

    def post(self, request, pk):
        if not grid_month_load.can_stage_grid_load(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may load a '
                           'month as DRAFT.'},
                status=status.HTTP_403_FORBIDDEN)
        batch = _grid_load_or_404(pk)
        if batch is None:
            return Response({'detail': 'No such grid load.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            grid_month_load.load_draft(batch, actor=request.user)
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(grid_month_load.batch_detail(batch, request.user))


class GridLoadActivateView(APIView):
    """POST {include_motor?} -> ACTIVATE a DRAFTED batch (Finance / Admin -
    the act that changes what the engine prices from). MOTOR versions need
    include_motor=true, the CLI's second key."""

    def post(self, request, pk):
        if not grid_month_load.can_activate_grid_load(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may activate a month '
                           'load.'},
                status=status.HTTP_403_FORBIDDEN)
        batch = _grid_load_or_404(pk)
        if batch is None:
            return Response({'detail': 'No such grid load.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            grid_month_load.activate(
                batch, actor=request.user,
                include_motor=_flag(request.data.get('include_motor')))
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(grid_month_load.batch_detail(batch, request.user))


class GridLoadAbandonView(APIView):
    """POST {reason} -> close a LINTED / DRAFTED batch; a DRAFTED batch's
    own DRAFT versions are archived (audited). Operations / Finance /
    Admin."""

    def post(self, request, pk):
        if not grid_month_load.can_stage_grid_load(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may abandon a '
                           'month load.'},
                status=status.HTTP_403_FORBIDDEN)
        batch = _grid_load_or_404(pk)
        if batch is None:
            return Response({'detail': 'No such grid load.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            grid_month_load.abandon(batch, actor=request.user,
                                    reason=request.data.get('reason'))
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(grid_month_load.batch_detail(batch, request.user))


# ---------------------------------------------------------------------------
# OPERABILITY-1 slice D (s107 follow-on 24): editing an inbound column layout
# as PROPOSE -> REVIEW -> APPLY. Role gate FIRST (a LOUD 403 before any
# lookup or parse), service validation -> 400 with `detail`, every act
# audited by the service. Nothing here writes a policy or a figure.
# ---------------------------------------------------------------------------

def _proposal_or_404(pk):
    if not _findable_pk(pk):
        return None
    return (models.TemplateProposal.objects
            .select_related('template', 'created_by', 'closed_by')
            .filter(pk=pk).first())


class TemplateProposalListView(APIView):
    """GET -> the canonical vocabulary, the live templates and every
    proposal. POST multipart or JSON {template_id?, name, source,
    sheet_name, header_row_index, column_map, note, file?} -> PROPOSE:
    diff + lint against the sample's real header row, writing NOTHING to
    the template. Operations / Finance / Admin."""
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        return Response(template_edits.index(request.user))

    def post(self, request):
        if not template_edits.can_propose_template(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may propose a '
                           'template change.'},
                status=status.HTTP_403_FORBIDDEN)
        # A non-object body (a JSON list, a bare string) must be a LOUD
        # 400, never an AttributeError 500 - the tests_calc_runs
        # precedent.
        if not hasattr(request.data, 'items'):
            return Response(
                {'detail': 'Send an object: {template_id?, name, source, '
                           'sheet_name, header_row_index, column_map, '
                           'note}.'},
                status=status.HTTP_400_BAD_REQUEST)
        payload = dict(request.data.items())
        column_map = payload.get('column_map')
        if isinstance(column_map, str):
            try:
                payload['column_map'] = json.loads(column_map)
            except ValueError:
                return Response(
                    {'detail': 'column_map must be valid JSON.'},
                    status=status.HTTP_400_BAD_REQUEST)
        upload = request.FILES.get('file')
        sample = None
        if upload is not None:
            # b'' is a real answer here ("you attached an empty file"), so the
            # service is told the difference - `sample is None` is the only
            # "no file" case.
            cap = template_edits.MAX_SAMPLE_BYTES
            size = getattr(upload, 'size', None)
            if size is not None and size > cap:
                return Response(
                    {'detail': 'the sample is %d bytes; the limit is %d.'
                               % (size, cap)},
                    status=status.HTTP_400_BAD_REQUEST)
            sample = upload.read(cap + 1)
            if len(sample) > cap:
                return Response(
                    {'detail': 'the sample is larger than the %d byte limit.'
                               % cap},
                    status=status.HTTP_400_BAD_REQUEST)
        try:
            proposal = template_edits.propose(
                payload, actor=request.user, sample=sample,
                sample_filename=getattr(upload, 'name', ''))
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(
            template_edits.proposal_detail(proposal, request.user),
            status=status.HTTP_201_CREATED)



class TemplateSampleView(APIView):
    """POST multipart {file, sheet_name?, header_row_index?} -> what the
    file's OWN header row holds: its sheets, the header labels and up to
    three values under each. The propose form's column PICKER is built from
    this, so an operator chooses a real column instead of typing a label
    that would match nothing. Reads only; stores nothing, audits nothing.
    Operations / Finance / Admin."""
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        if not template_edits.can_propose_template(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may read a '
                           'sample.'},
                status=status.HTTP_403_FORBIDDEN)
        upload = request.FILES.get('file')
        if upload is None:
            return Response({'detail': 'No file provided (field "file").'},
                            status=status.HTTP_400_BAD_REQUEST)
        cap = template_edits.MAX_SAMPLE_BYTES
        size = getattr(upload, 'size', None)
        if size is not None and size > cap:
            return Response(
                {'detail': 'the sample is %d bytes; the limit is %d.'
                           % (size, cap)},
                status=status.HTTP_400_BAD_REQUEST)
        data = upload.read(cap + 1)
        if len(data) > cap:
            return Response(
                {'detail': 'the sample is larger than the %d byte limit.' % cap},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            header_row = template_edits._clean_header_row(
                request.data.get('header_row_index', 0))
            body = template_edits.peek(
                data, getattr(upload, 'name', ''),
                str(request.data.get('sheet_name') or ''), header_row)
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(body)

class TemplateProposalDetailView(APIView):
    """GET -> one proposal with the diff and findings the reviewer saw."""

    def get(self, request, pk):
        proposal = _proposal_or_404(pk)
        if proposal is None:
            return Response({'detail': 'No such proposal.'},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(
            template_edits.proposal_detail(proposal, request.user))


class TemplateProposalApplyView(APIView):
    """POST -> write the proposed layout to the template row. Finance /
    Admin: a column map decides which figure the engine prices from."""

    def post(self, request, pk):
        if not template_edits.can_apply_template(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may apply a template '
                           'change.'},
                status=status.HTTP_403_FORBIDDEN)
        proposal = _proposal_or_404(pk)
        if proposal is None:
            return Response({'detail': 'No such proposal.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            template_edits.apply_proposal(proposal, actor=request.user)
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(
            template_edits.proposal_detail(proposal, request.user))


class TemplateProposalDiscardView(APIView):
    """POST {reason} -> close a proposal unapplied. Operations / Finance /
    Admin."""

    def post(self, request, pk):
        if not template_edits.can_propose_template(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may discard a '
                           'proposal.'},
                status=status.HTTP_403_FORBIDDEN)
        proposal = _proposal_or_404(pk)
        if proposal is None:
            return Response({'detail': 'No such proposal.'},
                            status=status.HTTP_404_NOT_FOUND)
        if not hasattr(request.data, 'items'):
            return Response({'detail': 'Send an object: {reason}.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            template_edits.discard(proposal, actor=request.user,
                                   reason=request.data.get('reason'))
        except (ValueError, ArithmeticError, DjangoValidationError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(
            template_edits.proposal_detail(proposal, request.user))


class SearchView(APIView):
    """GET ?q=<text> -> typed matches over policy numbers, partners (incl.
    aliases) and insurers (incl. aliases), capped per type with a LOUD
    `truncated` flag. A short/empty query returns an empty result set."""

    def get(self, request):
        return Response(search.search(request.query_params.get('q', '')))


# ---------------------------------------------------------------------------
# M7 - Reports & MIS (spec UI_STRUCTURE screen 9). READ-ONLY projections over
# the engine's already-computed records + recon + ingestion (core.reports);
# nothing recomputes money and engine.py is NOT imported by the report service
# (seam (a) untouched). Exports are user-initiated .xlsx downloads of synthetic/
# dev data - INTERNAL artifacts, NOT seam-(b) sends (K-2). All reads stay behind
# the IsAuthenticated default (the same posture as Master Payout / Dashboard).
# ---------------------------------------------------------------------------

def _report_filters(request):
    """The optional partner / insurer / product filters off the query string."""
    return {
        'partner': request.query_params.get('partner', ''),
        'insurer': request.query_params.get('insurer', ''),
        'product': request.query_params.get('product', ''),
    }


def _report_cycle(request):
    return (_parse_month(request.query_params.get('cycle'))
            or timezone.now().date().replace(day=1))


class ReportIndexView(APIView):
    """GET ?cycle=YYYY-MM -> the six-report picker metadata + the filter-dropdown
    facets over the cycle scope (so the screen can render the picker and the
    Partner / Insurer / Product selectors before any report is chosen)."""

    def get(self, request):
        cycle = _report_cycle(request)
        return Response({
            'cycle': cycle.strftime('%Y-%m'),
            'reports': reports.REPORT_META,
            'facets': reports.report_facets(cycle),
        })


class ReportView(APIView):
    """GET /reports/<key>/?cycle=&partner=&insurer=&product= -> one report's full
    self-describing payload (columns + rows + Python-summed totals + any aging +
    the scope-honesty note, or the BLOCKED state for Recovery). An unknown key is
    a LOUD 404. Facets ride along so the screen keeps its dropdowns fresh."""

    def get(self, request, key):
        cycle = _report_cycle(request)
        try:
            payload = reports.build_report(key, cycle, _report_filters(request))
        except KeyError:
            return Response({'detail': 'No such report.'},
                            status=status.HTTP_404_NOT_FOUND)
        payload['facets'] = reports.report_facets(cycle)
        if key == reports.RECOVERY:
            # REC-1: the Recovery report's row actions (settle directly /
            # write off) are the Finance tier's; the screen mirrors the gate
            # the settle views enforce. Absent for every other report.
            payload['can_settle'] = recoveries.can_settle(request.user)
        return Response(payload)


class ReportExportView(APIView):
    """GET /reports/<key>/export/?cycle=&filters -> the report as an .xlsx
    download (K-2: an internal artifact, not a seam-(b) send). A BLOCKED report
    (Recovery) cannot be exported - a LOUD 400, never an empty fabricated file;
    an unknown key is a 404."""

    def get(self, request, key):
        cycle = _report_cycle(request)
        try:
            payload = reports.build_report(key, cycle, _report_filters(request))
        except KeyError:
            return Response({'detail': 'No such report.'},
                            status=status.HTTP_404_NOT_FOUND)
        if payload.get('blocked'):
            return Response(
                {'detail': 'The %s report is blocked (%s) and cannot be '
                           'exported.' % (payload['title'],
                                          payload['blocked']['gap'])},
                status=status.HTTP_400_BAD_REQUEST)
        wb = reports_export.build_report_xlsx(payload)
        resp = HttpResponse(content_type=XLSX_CONTENT_TYPE)
        resp['Content-Disposition'] = (
            'attachment; filename="concord-%s-%s.xlsx"'
            % (key, cycle.strftime('%Y-%m')))
        wb.save(resp)
        return resp


class MasterPayoutExportView(APIView):
    """GET /reports/master-payout/export/?cycle= -> the cycle's Master Payout
    sheet as the A1b 36-column (A..AJ) .xlsx contract (K-2 internal artifact).
    A computed-money column for a HELD / motor record exports the HOLD marker,
    never a number (NO SILENT WRONG PAYOUT)."""

    def get(self, request):
        cycle = _report_cycle(request)
        wb = reports_export.build_master_payout_xlsx(cycle)
        resp = HttpResponse(content_type=XLSX_CONTENT_TYPE)
        resp['Content-Disposition'] = (
            'attachment; filename="concord-master-payout-%s.xlsx"'
            % cycle.strftime('%Y-%m'))
        wb.save(resp)
        return resp


# ---------------------------------------------------------------------------
# M6 - Partner MIS & Invoices (U-10, spec UI_STRUCTURE screen 8). The /invoices
# screen: per-partner payout BATCHES + the two outbound documents (partner MIS +
# payout advice) + generate / stage-for-send. Reads are behind the
# IsAuthenticated default; generate + stage are Finance/Admin (the server
# re-enforces - a wrong role is a LOUD 403). STAGE is STAGED-only - NO dispatch
# path is built (seam (b), mirrors Notifications). Nothing recomputes money and
# engine.py is NOT imported by the invoices service (seam (a) untouched); every
# batch lands on synthetic/dev data (seam (c)). Document downloads are K-2
# internal artifacts (a user-initiated .xlsx of synthetic data), not a seam-(b)
# send.
# ---------------------------------------------------------------------------

def _invoice_cycle(request):
    return (_parse_month(request.query_params.get('cycle'))
            or timezone.now().date().replace(day=1))


class InvoiceIndexView(APIView):
    """GET ?cycle=YYYY-MM -> the KPI row + one row per partner on the cycle's
    sheet (generated / staged / not-generated / on-hold) + the list-filter
    counts. `can_generate` mirrors the server gate (Finance/Admin)."""

    def get(self, request):
        cycle = _invoice_cycle(request)
        payload = invoices.build_index(cycle)
        payload['can_generate'] = invoices.can_generate_invoices(request.user)
        return Response(payload)


class InvoiceSendLogView(APIView):
    """GET ?cycle= -> the staged batches (the send log). Every row is STAGED and
    NOTHING is dispatched (seam (b))."""

    def get(self, request):
        return Response(invoices.send_log(_invoice_cycle(request)))


class InvoiceDetailView(APIView):
    """GET /invoices/partner/<id>/?cycle= -> one partner's batch detail (the
    drawer): summary + net card + documents list + held-excluded note + delivery
    block + the role-aware action availability. An unknown partner is a 404."""

    def get(self, request, partner_id):
        cycle = _invoice_cycle(request)
        try:
            return Response(invoices.build_detail(cycle, partner_id, request.user))
        except KeyError:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)


class SignedInvoiceView(APIView):
    """SIGNED-INVOICE-1 (Tanish 2026-09-21). POST /invoices/partner/<id>/
    signed/?cycle= - upload the partner-SIGNED payout-advice PDF; it attaches
    to the cycle's generated batch (re-upload supersedes; both audited).
    Operations/Finance/Admin upload; any authenticated role downloads via
    GET (404 until one is uploaded). The platform still dispatches nothing -
    this is an INBOUND record of the partner's signature (seam (b) intact)."""
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, partner_id):
        if not invoices.can_upload_signed_invoice(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may attach '
                           'the signed invoice.'},
                status=status.HTTP_403_FORBIDDEN)
        cycle = _invoice_cycle(request)
        upload = request.FILES.get('file')
        if upload is None:
            return Response(
                {'detail': 'Attach the signed PDF as `file`.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            info = invoices.store_signed_invoice(
                cycle, partner_id, upload.name, upload.read(), request.user)
        except KeyError:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(info, status=status.HTTP_201_CREATED)

    def get(self, request, partner_id):
        cycle = _invoice_cycle(request)
        doc = invoices.signed_invoice_document(cycle, partner_id)
        if doc is None:
            return Response(
                {'detail': 'No signed invoice has been uploaded for this '
                           'partner and cycle yet.'},
                status=status.HTTP_404_NOT_FOUND)
        resp = HttpResponse(documents.load(doc),
                            content_type=doc.content_type or 'application/pdf')
        resp['Content-Disposition'] = (
            'attachment; filename="%s"' % doc.original_filename)
        return resp


class InvoiceDocumentView(APIView):
    """GET /invoices/partner/<id>/<mis|invoice>/?cycle= -> the document preview
    payload. A partner with NO payable policy has no document (an on-hold partner
    is never given a fabricated zero payout) - a LOUD 400 with the reason; an
    unknown partner is a 404.

    E2 scope boundary (deliberate, tracked): this JSON preview re-derives LIVE
    from the current cycle scope every request. The downloadable .xlsx EXPORT
    (InvoiceDocumentExportView), the drawer net card and the batch total all read
    the FROZEN generate-time snapshot. On the synthetic seed data (static scope)
    the two agree; freezing the rich preview PAYLOAD to match the stored artifact
    needs a stored-payload representation and folds into E3 (partner portal),
    where partners actually view these documents (extends the U-10 snapshot-vs-
    live follow-up). The record of truth for money is the frozen snapshot."""

    def get(self, request, partner_id, doc):
        cycle = _invoice_cycle(request)
        try:
            if doc == 'mis':
                payload = invoices.partner_mis_document(cycle, partner_id)
                empty = payload.get('totals') is None
            else:
                payload = invoices.partner_payout_advice(cycle, partner_id)
                empty = payload.get('policies', 0) == 0
        except KeyError:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            # ADVICE FOOT bound: cross-column drift beyond one paisa per
            # payable row is a real data defect - a LOUD 400 naming it,
            # never a 500 and never an absorbed adjustment line.
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        if empty:
            return Response(
                {'detail': 'This partner has no payable policy this cycle, so '
                           'there is no payout document to preview.'},
                status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)


class InvoiceDocumentExportView(APIView):
    """GET /invoices/partner/<id>/<mis|invoice>/export/?cycle= -> the document as
    an .xlsx download (K-2 internal artifact).

    E2: once a batch is generated/staged, the FROZEN stored copy is served
    (the bytes rendered at generate time) so a re-download never re-derives - no
    snapshot-vs-live drift. Before generation there is no stored copy, so an
    ungenerated preview re-derives live; no payable policy is a LOUD 400 (never
    an empty fabricated file); an unknown partner is a 404.

    AND THE CASE E2's PROMISE USED TO SKIP (AUD-D1-006, s107 follow-on 48):
    a batch that IS generated/staged/sent/paid but whose stored Document is
    GONE. That took the same branch as "not generated yet" and served a live
    re-derivation of a batch frozen weeks earlier, silently. It is now a LOUD
    409 naming the missing copy and the way out that exists from that
    batch's own state - the promise above is only true if its failure is
    visible."""

    def get(self, request, partner_id, doc):
        cycle = _invoice_cycle(request)
        # Serve the frozen artifact when it exists (generated/staged batch).
        stored = invoices.stored_document(cycle, partner_id, doc)
        if stored is not None:
            resp = HttpResponse(documents.load(stored),
                                content_type=stored.content_type
                                or XLSX_CONTENT_TYPE)
            resp['Content-Disposition'] = (
                'attachment; filename="%s"' % stored.original_filename)
            return resp
        # AUD-D1-006 (s107 follow-on 48): a built batch whose frozen copy
        # is GONE must NOT fall through to the live re-derivation - that is
        # the drift E2 promises cannot happen, happening silently. LOUD 409,
        # naming the way out that exists from this batch's own state.
        missing = invoices.frozen_copy_missing_reason(cycle, partner_id, doc)
        if missing:
            return Response({'detail': missing},
                            status=status.HTTP_409_CONFLICT)
        # No stored copy at all: re-derive the ungenerated preview live.
        try:
            if doc == 'mis':
                payload = invoices.partner_mis_document(cycle, partner_id)
                empty = payload.get('totals') is None
                wb = invoices_export.build_partner_mis_xlsx(payload)
                slug = 'partner-mis'
            else:
                payload = invoices.partner_payout_advice(cycle, partner_id)
                empty = payload.get('policies', 0) == 0
                wb = invoices_export.build_payout_advice_xlsx(payload)
                slug = 'payout-advice'
        except KeyError:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            # ADVICE FOOT bound: cross-column drift beyond one paisa per
            # payable row is a real data defect - a LOUD 400 naming it,
            # never a 500 and never an absorbed adjustment line.
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        if empty:
            return Response(
                {'detail': 'This partner has no payable policy this cycle - '
                           'nothing to export.'},
                status=status.HTTP_400_BAD_REQUEST)
        resp = HttpResponse(content_type=XLSX_CONTENT_TYPE)
        resp['Content-Disposition'] = (
            'attachment; filename="concord-%s-%d-%s.xlsx"'
            % (slug, partner_id, cycle.strftime('%Y-%m')))
        wb.save(resp)
        return resp


class InvoiceGenerateView(APIView):
    """POST /invoices/partner/<id>/generate/?cycle= -> generate (or re-generate)
    the partner's payout batch + invoice for the cycle. Finance/Admin only (a
    wrong role is a LOUD 403, deny-before-write); an on-hold partner (no payable
    policy) is a LOUD 400 (NO SILENT WRONG PAYOUT); an unknown partner is a 404.
    Returns the refreshed detail."""

    def post(self, request, partner_id):
        if not invoices.can_generate_invoices(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may generate a partner '
                           'payout.'},
                status=status.HTTP_403_FORBIDDEN)
        cycle = _invoice_cycle(request)
        try:
            return Response(invoices.generate_batch(cycle, partner_id,
                                                    request.user))
        except KeyError:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)


class InvoiceStageView(APIView):
    """POST /invoices/partner/<id>/stage/?cycle= -> stage the generated batch for
    send. STAGED only - NOTHING is dispatched (seam (b)). Finance/Admin only (a
    wrong role is a LOUD 403); no generated batch / wrong state is a LOUD 400.
    Returns the refreshed detail."""

    def post(self, request, partner_id):
        if not invoices.can_generate_invoices(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may stage a partner payout.'},
                status=status.HTTP_403_FORBIDDEN)
        cycle = _invoice_cycle(request)
        try:
            return Response(invoices.stage_batch(cycle, partner_id, request.user))
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)


class InvoiceWithdrawView(APIView):
    """POST /invoices/partner/<id>/withdraw/?cycle= -> take a STAGED batch back
    to GENERATED so it can be corrected and re-footed. The way OUT of the dead
    end the lifecycle guards would otherwise create: staging was terminal, so a
    record inside a staged batch could be neither corrected, killed nor
    re-generated by any route. Finance/Admin only (a wrong role is a LOUD 403,
    deny-before-write); no batch / not staged / a recorded settlement is a LOUD
    400. Nothing is dispatched either way (seam (b)). Returns the refreshed
    detail."""

    def post(self, request, partner_id):
        if not invoices.can_generate_invoices(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may withdraw a staged '
                           'partner payout.'},
                status=status.HTTP_403_FORBIDDEN)
        cycle = _invoice_cycle(request)
        try:
            return Response(invoices.withdraw_batch(cycle, partner_id,
                                                    request.user))
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# Partners (U-5, spec screen 10). READ endpoints over the partner master +
# alias mappings + effective-dated slab provenance. Any authenticated staff
# user may READ the directory; the write side (alias add/remove, slab
# assignment - a later increment) is gated in core.partners (single source).
# Money-neutral: nothing here rates or pays (engine.py untouched).
# ---------------------------------------------------------------------------

class PartnerListView(APIView):
    """GET ?q=<text> -> the partner directory (newest-cleaned first is not
    meaningful here, so alphabetical by name). `q` matches the canonical name,
    the partner_code, or any alias raw spelling (case-insensitive). alias_count
    is annotated so the list never fans out into per-row COUNT queries.

    POST -> create a partner (master-onboarding task 2;
    partners.create_partner). THE REFUSAL IS THE POINT: the three
    vendor_sync.REQUIRED_FOR_CREATE money fields are mandatory with no
    default and no inference - partner_type SELECTS the rate grid, so a
    missing field is a LOUD 400 naming it, and nothing is written.
    Ops/Finance/Admin (partners.can_edit_partners; 403 before any write)."""

    def get(self, request):
        qs = (models.Partner.objects
              .annotate(alias_count=Count('aliases', distinct=True))
              .order_by('name'))
        q = (request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(partner_code__icontains=q)
                | Q(aliases__raw_name__icontains=q)).distinct()
        return Response(
            serializers.PartnerListSerializer(qs, many=True).data)

    def post(self, request):
        if not partners.can_edit_partners(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may create '
                           'a partner.'},
                status=status.HTTP_403_FORBIDDEN)
        try:
            partner = partners.create_partner(request.data,
                                              actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return _partner_detail_response(partner.pk,
                                        code=status.HTTP_201_CREATED)


class PartnerDetailView(APIView):
    """GET one partner's full record: every master field + alias mappings +
    slab assignments + the slab resolution (source + reason).

    PATCH -> correct the partner's COMMERCIAL fields (slice 4:
    partners.update_partner_commercials - partner_type / gst_registered /
    tds_basis / state_code / gstin). Ops/Finance/Admin
    (partners.can_edit_partners; a wrong role is a LOUD 403 BEFORE any write).
    Every violation is a LOUD 400 with nothing written, and every real change
    writes ONE AuditLog row carrying before -> after - which is the point: the
    bare-admin route this replaces wrote none. A change to a MONEY-steering
    field returns a recompute warning naming the cycles whose figures were
    computed under the old value; it warns, it never re-derives (that is a
    money-path act with its own sign-off)."""

    def get(self, request, pk):
        partner = (models.Partner.objects
                   .annotate(alias_count=Count('aliases', distinct=True))
                   .filter(pk=pk).first())
        if partner is None:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        return Response(
            serializers.PartnerDetailSerializer(partner).data)

    def patch(self, request, pk):
        if not partners.can_edit_partners(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may correct '
                           'a partner master record.'},
                status=status.HTTP_403_FORBIDDEN)
        partner = models.Partner.objects.filter(pk=pk).first()
        if partner is None:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            result = partners.update_partner_commercials(
                partner, request.data, actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        response = _partner_detail_response(pk)
        response.data['correction'] = {
            'changed': result['changed'],
            'recompute_warning': result['recompute_warning'],
        }
        return response


def _partner_detail_response(pk, code=status.HTTP_200_OK):
    """The updated partner (with the alias_count annotation the serializer
    needs) after a write - the frontend refreshes its drawer from this."""
    partner = (models.Partner.objects
               .annotate(alias_count=Count('aliases', distinct=True))
               .filter(pk=pk).first())
    return Response(serializers.PartnerDetailSerializer(partner).data,
                    status=code)


class PartnerSlabListView(APIView):
    """U-5(iii): GET -> the ASSIGNABLE slabs (active only), for the slab-assign
    control. Read; any authenticated staff user (the assign WRITE is the gated
    surface, not the pick list)."""

    def get(self, request):
        rows = (models.PartnerSlab.objects.filter(is_active=True)
                .order_by('ordering', 'code'))
        return Response([{'code': s.code, 'label': s.label} for s in rows])


class PartnerAliasView(APIView):
    """U-5(iii): POST {raw_name} -> add an alias (audited). A GAP-S2f collision
    (the spelling already resolves to a canonical partner or an existing alias)
    is a LOUD 400. Ops/Finance/Admin only (partners.can_edit_partners; a wrong
    role is a LOUD 403 - the server is the enforcement point, the UI mirrors)."""

    def post(self, request, pk):
        if not partners.can_edit_partners(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may edit '
                           'partner aliases.'},
                status=status.HTTP_403_FORBIDDEN)
        partner = models.Partner.objects.filter(pk=pk).first()
        if partner is None:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            partners.add_alias(partner, request.data.get('raw_name'),
                               actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return _partner_detail_response(pk, code=status.HTTP_201_CREATED)


class PartnerAliasDeleteView(APIView):
    """U-5(iii): DELETE one alias (audited; the before-snapshot IS the history).
    Same Ops/Finance/Admin gate."""

    def delete(self, request, pk, alias_pk):
        if not partners.can_edit_partners(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may edit '
                           'partner aliases.'},
                status=status.HTTP_403_FORBIDDEN)
        alias = models.PartnerAlias.objects.filter(
            pk=alias_pk, partner_id=pk).first()
        if alias is None:
            return Response({'detail': 'No such alias for this partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        partners.remove_alias(alias, actor=request.user)
        return _partner_detail_response(pk)


class PartnerPayableView(APIView):
    """POST partners/<pk>/payable/ {is_payable, reason} ->
    PARTNER-PAYABLE-SCREEN: switch a partner payable or non-payable, audited
    both ways (partners.set_payable - the command set_partner_payable's own
    act). Stopping needs the reason; the reply carries the warning about
    money that already exists. Finance / Admin."""

    def post(self, request, pk):
        if not partners.can_set_payable(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may stop or restart a '
                           'partner\'s payout.'},
                status=status.HTTP_403_FORBIDDEN)
        partner = models.Partner.objects.filter(pk=pk).first()
        if partner is None:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        data = request.data if isinstance(request.data, dict) else {}
        wanted = data.get('is_payable')
        if not isinstance(wanted, bool):
            # Never coerce: the string "false" is truthy, and reading it as
            # "payable" would restart a payout someone meant to stop.
            return Response(
                {'detail': 'is_payable must be true or false.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            result = partners.set_payable(
                partner, wanted, reason=str(data.get('reason') or ''),
                actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        response = _partner_detail_response(pk)
        response.data['payability'] = {'changed': result['changed'],
                                       'warning': result['warning']}
        return response


class PartnerIdentityView(APIView):
    """POST partners/<pk>/identity/ {name?, partner_code?, note?} ->
    PARTNER-FIX-1: correct a partner's canonical name and/or code on the
    screen (partners.set_partner_identity). A rename keeps the old spelling
    as an alias; a code is the code alone and names one partner; '' clears
    it. Ops/Finance/Admin (partners.can_edit_partners)."""

    def post(self, request, pk):
        if not partners.can_edit_partners(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may correct '
                           'a partner\'s name or code.'},
                status=status.HTTP_403_FORBIDDEN)
        partner = models.Partner.objects.filter(pk=pk).first()
        if partner is None:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        data = request.data if isinstance(request.data, dict) else {}
        if 'name' not in data and 'partner_code' not in data:
            return Response(
                {'detail': 'Nothing to change - send name and/or '
                           'partner_code.'},
                status=status.HTTP_400_BAD_REQUEST)
        # A sent-but-empty code clears it; an absent one leaves it.
        code = (str(data.get('partner_code') or '')
                if 'partner_code' in data else None)
        try:
            partners.set_partner_identity(
                partner, name=data.get('name'), partner_code=code,
                actor=request.user, note=str(data.get('note') or ''))
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return _partner_detail_response(pk)


class PartnerMergeView(APIView):
    """PARTNER-FIX-1: merge a duplicate partner into the one kept.

    GET partners/<pk>/merge/?into=<id> -> the plan (what moves, which
    money fields differ, every blocker) - a READ the screen shows first.
    POST partners/<pk>/merge/ {into, note?} -> partners.merge_partner: the
    duplicate's staged rows, policies and aliases move, its name becomes an
    alias of the partner kept, and it is deleted; refused in full while any
    money has been done on it. Returns the KEPT partner. Ops/Finance/Admin."""

    def _pair(self, request, pk, into):
        dup = models.Partner.objects.filter(pk=pk).first()
        if dup is None:
            return None, None, Response({'detail': 'No such partner.'},
                                        status=status.HTTP_404_NOT_FOUND)
        try:
            keep = models.Partner.objects.filter(pk=int(into)).first()
        except (TypeError, ValueError):
            keep = None
        if keep is None:
            return dup, None, Response(
                {'detail': 'Choose the partner to keep.'},
                status=status.HTTP_400_BAD_REQUEST)
        return dup, keep, None

    def get(self, request, pk):
        dup, keep, err = self._pair(request, pk,
                                    request.query_params.get('into'))
        if err is not None:
            return err
        return Response(partners.merge_plan(dup, keep))

    def post(self, request, pk):
        if not partners.can_edit_partners(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may merge '
                           'partners.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        dup, keep, err = self._pair(request, pk, data.get('into'))
        if err is not None:
            return err
        try:
            snapshot = partners.merge_partner(
                dup, keep, actor=request.user,
                note=str(data.get('note') or ''))
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        response = _partner_detail_response(keep.pk)
        response.data['merge'] = {
            'merged_name': snapshot['merged_name'],
            'moves': snapshot['moves'],
            'merged_name_kept_as_alias':
                snapshot['merged_name_kept_as_alias'],
        }
        return response


class PartnerLookalikeView(APIView):
    """GET partners/lookalike/?name=<text> -> PARTNER-FIX-1: the existing
    partner a new name looks like ({'match': {...}, 'sentence'} or
    {'match': null}) - read by Create partner BEFORE the press, so the
    person sees "use Map to existing" instead of minting a duplicate.
    create_partner refuses the same look-alike unless confirm_new."""

    def get(self, request):
        name = (request.query_params.get('name') or '').strip()
        like = partners.find_lookalike(name) if name else None
        if like is None:
            return Response({'match': None, 'sentence': ''})
        return Response({
            'match': {'id': like.pk, 'name': like.name,
                      'partner_code': like.partner_code},
            'sentence': partners.lookalike_sentence(name, like),
        })


class PartnerSlabAssignView(APIView):
    """U-5(iii): POST {slab_code, effective_month, note?} -> assign a slab
    (audited via partner_slabs.assign_slab). Finance/Admin only (slab steers
    WHICH grid rates the partner - can_assign_slab; a wrong role is a LOUD 403).
    A retired slab, a non-first-of-month date, or a duplicate active month is a
    LOUD 400 (never a silent mis-assignment). SYNTHETIC/dev partners only."""

    def post(self, request, pk):
        if not partners.can_assign_slab(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may assign a partner slab.'},
                status=status.HTTP_403_FORBIDDEN)
        partner = models.Partner.objects.filter(pk=pk).first()
        if partner is None:
            return Response({'detail': 'No such partner.'},
                            status=status.HTTP_404_NOT_FOUND)
        slab = models.PartnerSlab.objects.filter(
            code=request.data.get('slab_code')).first()
        if slab is None:
            return Response({'detail': 'No such slab.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            month = datetime.strptime(
                (request.data.get('effective_month') or '').strip(),
                '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return Response(
                {'detail': 'effective_month must be a date (YYYY-MM-DD), the '
                           'first of the month.'},
                status=status.HTTP_400_BAD_REQUEST)
        note = str(request.data.get('note') or '').strip()
        try:
            partner_slabs.assign_slab(partner, slab, month,
                                      actor=request.user, note=note)
        except (ValueError, IntegrityError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return _partner_detail_response(pk, code=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# M10 - Audit log (spec UI_STRUCTURE screen 13). READ-ONLY over the append-only
# AuditLog: a filtered, paginated, newest-first compliance timeline. NO write
# route exposes the model (append-only is enforced at the model layer too);
# nothing is computed or sent, and engine.py is not imported (seam (a)). The
# view GATE + filters + facets + page limits are single-sourced in core.audit.
# Deny-by-default: Admin/Finance only (a wrong role is a LOUD 403 before any row
# is read); the frontend nav/route gate mirrors it, the server is the truth.
# ---------------------------------------------------------------------------

class AuditLogListView(APIView):
    """GET ?page=&page_size=&action=&entity_type=&entity_id=&actor=&since=&until=
    -> the filtered, paginated, newest-first audit trail + a facets block for the
    UI's filter controls. The append-only log is UNBOUNDED, so the response is
    always paged (never fetch-all); a malformed page / date is a LOUD 400, a
    denied role a LOUD 403 (deny-before-read)."""

    def get(self, request):
        # Deny-by-default role gate FIRST - no audit row is read for a denied
        # role (Operations / Viewer). Admin / Finance only (compliance surface).
        if not audit.can_view(request.user):
            return Response(
                {'detail': 'Only Admin and Finance may view the audit log.'},
                status=status.HTTP_403_FORBIDDEN)

        try:
            page = int(request.query_params.get('page', 1) or 1)
        except (TypeError, ValueError):
            return Response({'detail': 'page must be an integer.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if page < 1:
            return Response({'detail': 'page must be >= 1.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            page_size = int(request.query_params.get(
                'page_size', audit.DEFAULT_PAGE_SIZE) or audit.DEFAULT_PAGE_SIZE)
        except (TypeError, ValueError):
            return Response({'detail': 'page_size must be an integer.'},
                            status=status.HTTP_400_BAD_REQUEST)
        page_size = max(1, min(page_size, audit.MAX_PAGE_SIZE))

        # Newest-first (override the model's oldest-first Meta ordering); -id
        # breaks ties so same-second rows page deterministically.
        qs = (models.AuditLog.objects.select_related('actor')
              .order_by('-timestamp', '-id'))
        try:
            qs = audit.apply_filters(qs, request.query_params)
        except ValueError:
            return Response(
                {'detail': 'since / until must be dates (YYYY-MM-DD).'},
                status=status.HTTP_400_BAD_REQUEST)

        total = qs.count()
        start = (page - 1) * page_size
        rows = list(qs[start:start + page_size])
        return Response({
            'results': serializers.AuditLogSerializer(rows, many=True).data,
            'page': page,
            'page_size': page_size,
            'total': total,
            'has_next': start + page_size < total,
            'facets': audit.facets(),
        })


# ---------------------------------------------------------------------------
# Users & Roles (U-7, spec screen 12, M9). ADMIN ONLY - the whole screen (read
# AND write) is gated on users.can_admin_users (single source); a wrong role is
# a LOUD 403 before any row is read/written. The permissions matrix is DERIVED
# from the real role gates (never redeclared). Writes (activate/deactivate,
# role change) are audited with guardrails (no self-lockout, no last-admin
# removal). Money-neutral: engine.py not imported (seam (a) untouched); writes
# land on dev/synthetic User rows (seam (c)); nothing is sent (seam (b)).
# ---------------------------------------------------------------------------

def _users_payload(current_user):
    """The Users & Roles screen payload: the user directory + the read-only
    permissions matrix. Shared by the list GET and every post-write refresh so
    the screen updates (table + matrix) in one round-trip."""
    return {
        'users': users.list_rows(current_user),
        'matrix': users.permission_matrix(),
        'can_admin': users.can_admin_users(current_user),
        'current_user_id': getattr(current_user, 'pk', None),
    }


class UserListView(APIView):
    """GET -> the platform user directory + the derived read-only permissions
    matrix. Admin only (deny-before-read); a wrong role is a LOUD 403."""

    def get(self, request):
        if not users.can_admin_users(request.user):
            return Response(
                {'detail': 'Only Admin may view Users & Roles.'},
                status=status.HTTP_403_FORBIDDEN)
        return Response(_users_payload(request.user))


class UserActiveView(APIView):
    """POST {is_active: bool} -> activate / deactivate a user (audited). Admin
    only (a wrong role is a LOUD 403). A guard violation (self-deactivate, last
    active admin) is a LOUD 400. Returns the refreshed payload."""

    def post(self, request, pk):
        if not users.can_admin_users(request.user):
            return Response(
                {'detail': 'Only Admin may activate or deactivate a user.'},
                status=status.HTTP_403_FORBIDDEN)
        target = models.User.objects.filter(pk=pk).first()
        if target is None:
            return Response({'detail': 'No such user.'},
                            status=status.HTTP_404_NOT_FOUND)
        # Require a real JSON boolean - do NOT bool()-coerce (a truthy string
        # like "false" would silently flip the account the WRONG way; a
        # NO-SILENT-WRONG 400 beats a plausible mis-toggle).
        raw_active = request.data.get('is_active')
        if not isinstance(raw_active, bool):
            return Response(
                {'detail': 'is_active must be a boolean (true or false).'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            users.set_active(target, raw_active, actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(_users_payload(request.user))


class UserRoleView(APIView):
    """POST {role} -> reassign a user's role (audited). Admin only (a wrong role
    is a LOUD 403). An unknown role or a guard violation (self role-change, last
    active admin) is a LOUD 400. Returns the refreshed payload."""

    def post(self, request, pk):
        if not users.can_admin_users(request.user):
            return Response(
                {'detail': 'Only Admin may change a user role.'},
                status=status.HTTP_403_FORBIDDEN)
        target = models.User.objects.filter(pk=pk).first()
        if target is None:
            return Response({'detail': 'No such user.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            users.set_role(target, request.data.get('role', ''),
                           actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(_users_payload(request.user))


class UserPartnerView(APIView):
    """POST {partner_id: int | null} -> link a PARTNER-role login to its
    Partner, or unlink it (PARTNER-PORTAL-1). Admin only; a guard violation
    (staff role, unknown partner) is a LOUD 400. Audited. Returns the
    refreshed payload."""

    def post(self, request, pk):
        if not users.can_admin_users(request.user):
            return Response(
                {'detail': 'Only Admin may link a partner login.'},
                status=status.HTTP_403_FORBIDDEN)
        target = models.User.objects.filter(pk=pk).first()
        if target is None:
            return Response({'detail': 'No such user.'},
                            status=status.HTTP_404_NOT_FOUND)
        raw = request.data.get('partner_id', 'MISSING')
        if raw == 'MISSING' or not (raw is None or isinstance(raw, int)):
            return Response(
                {'detail': 'partner_id must be a partner id or null.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            users.set_partner_link(target, raw, actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(_users_payload(request.user))


# ---------------------------------------------------------------------------
# Notifications (U-8, spec screen 11, M8). The in-app feed + send log over
# staged platform events. Any authenticated user may view + acknowledge (the
# ops feed is not role-gated - unlike the compliance Audit Log). STAGED-ONLY by
# construction: there is NO dispatch endpoint here (no send action) - email
# delivery is a future gated-sends sprint (seam (b)). Money-neutral: engine.py
# is not imported; no figure is computed or reformatted.
# ---------------------------------------------------------------------------

class NotificationListView(APIView):
    """GET ?page=&page_size=&kind=&severity=&status=&read=&since=&until=
    -> the filtered, paginated, newest-first notification feed + a facets block
    (filter options + unread / staged totals). The feed is unbounded, so the
    response is always paged; a malformed page / date is a LOUD 400."""

    def get(self, request):
        try:
            page = int(request.query_params.get('page', 1) or 1)
        except (TypeError, ValueError):
            return Response({'detail': 'page must be an integer.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if page < 1:
            return Response({'detail': 'page must be >= 1.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            page_size = int(request.query_params.get(
                'page_size', notifications.DEFAULT_PAGE_SIZE)
                or notifications.DEFAULT_PAGE_SIZE)
        except (TypeError, ValueError):
            return Response({'detail': 'page_size must be an integer.'},
                            status=status.HTTP_400_BAD_REQUEST)
        page_size = max(1, min(page_size, notifications.MAX_PAGE_SIZE))

        # Model Meta already orders newest-first (-created_at, -id).
        qs = models.Notification.objects.select_related(
            'actor', 'commission_record')
        try:
            qs = notifications.apply_filters(qs, request.query_params)
        except ValueError:
            return Response(
                {'detail': 'since / until must be dates (YYYY-MM-DD).'},
                status=status.HTTP_400_BAD_REQUEST)

        total = qs.count()
        start = (page - 1) * page_size
        rows = list(qs[start:start + page_size])
        return Response({
            'results': serializers.NotificationSerializer(rows, many=True).data,
            'page': page,
            'page_size': page_size,
            'total': total,
            'has_next': start + page_size < total,
            'facets': notifications.facets(),
        })


class NotificationReadView(APIView):
    """POST {read: bool} -> mark one notification read / unread (the feed
    acknowledgement; `read` defaults to true). Requires a real JSON boolean
    when supplied - no coercion (a truthy string would flip the wrong way).
    Returns the updated row + the refreshed unread / staged totals."""

    def post(self, request, pk):
        target = models.Notification.objects.filter(pk=pk).first()
        if target is None:
            return Response({'detail': 'No such notification.'},
                            status=status.HTTP_404_NOT_FOUND)
        raw = request.data.get('read', True)
        if not isinstance(raw, bool):
            return Response(
                {'detail': 'read must be a boolean (true or false).'},
                status=status.HTTP_400_BAD_REQUEST)
        notifications.mark_read(target, raw)
        target.refresh_from_db()
        return Response({
            'notification': serializers.NotificationSerializer(target).data,
            'facets': notifications.facets(),
        })


class NotificationReadAllView(APIView):
    """POST -> mark every currently-unread notification read. Returns the number
    changed + the refreshed facets (so the feed's unread badge updates in one
    round-trip)."""

    def post(self, request):
        changed = notifications.mark_all_read()
        return Response({'changed': changed, 'facets': notifications.facets()})


# ---------------------------------------------------------------------------
# DR-3 - Vendor / Partner sync (stage -> review -> commit)
# ---------------------------------------------------------------------------

class VendorSyncListView(APIView):
    """GET -> every vendor sync batch, newest first, with derived counts +
    whether the requesting role may commit (the UI mirrors; the commit view
    re-enforces)."""

    def get(self, request):
        qs = models.VendorSyncBatch.objects.order_by('-created_at', '-id')
        return Response({
            'batches': serializers.VendorSyncBatchSerializer(
                qs, many=True).data,
            'can_commit': vendor_sync.can_commit(request.user),
            'can_import': vendor_sync.can_import(request.user),
        })


class VendorSyncImportView(APIView):
    """POST a vendor payload -> a staged + classified batch (the Partner
    master is untouched). Accepts a multipart JSON file (field "file") or the
    payload itself as the JSON body. An unreadable payload is a LOUD 400 with
    the FAILED batch attached - never a silent empty batch.

    Ops/Finance/Admin (vendor_sync.VENDOR_IMPORT_ROLES, AUD-E3-002 s87):
    staging cannot touch the master, but it IS a write surface - deny
    before anything is staged. The list payload's can_import mirrors
    this for the UI; the server stays the enforcement point."""
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        if not vendor_sync.can_import(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may '
                           'stage a vendor payload.'},
                status=status.HTTP_403_FORBIDDEN)
        upload = request.FILES.get('file')
        if upload is not None:
            try:
                payload = json.loads(upload.read().decode('utf-8'))
            except (ValueError, UnicodeDecodeError) as exc:
                return Response(
                    {'detail': 'Not a valid JSON payload: %s' % exc},
                    status=status.HTTP_400_BAD_REQUEST)
            label = 'upload:%s' % getattr(upload, 'name', 'payload.json')
            filename = getattr(upload, 'name', '')
        else:
            payload = request.data
            label = 'api-import'
            filename = ''
        batch = vendor_sync.stage_payload(
            payload, source_label=label, filename=filename,
            actor=request.user if request.user.is_authenticated else None)
        data = serializers.VendorSyncBatchSerializer(batch).data
        if batch.status == models.VendorSyncBatchStatus.FAILED:
            return Response(
                {'detail': 'Could not read the payload: %s' % batch.notes,
                 'batch': data},
                status=status.HTTP_400_BAD_REQUEST)
        return Response(data, status=status.HTTP_201_CREATED)


class VendorSyncDetailView(generics.RetrieveAPIView):
    queryset = models.VendorSyncBatch.objects.all()
    serializer_class = serializers.VendorSyncBatchDetailSerializer


class VendorSyncCommitView(APIView):
    """POST -> apply the batch's committable rows to the Partner master.
    Finance/Admin only (vendor_sync.VENDOR_COMMIT_ROLES) - the seam-(c)-
    sensitive act when the payload is real; audited by the service. A
    non-STAGED batch (re-commit) is a LOUD 400."""

    def post(self, request, pk):
        if not vendor_sync.can_commit(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may commit a vendor '
                           'sync batch to the partner master.'},
                status=status.HTTP_403_FORBIDDEN)
        batch = models.VendorSyncBatch.objects.filter(pk=pk).first()
        if batch is None:
            return Response({'detail': 'No such vendor sync batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            summary = vendor_sync.commit_batch(batch, actor=request.user)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'summary': summary,
            'batch': serializers.VendorSyncBatchDetailSerializer(batch).data,
        })


# ---------------------------------------------------------------------------
# E5 - Payment / TDS / GST accounting ledger (record facts, execute nothing)
# ---------------------------------------------------------------------------
# The ledger RECORDS what happened to a payout after approval; it computes no
# money (engine.py is not imported by the service) and EXECUTES no payment (a
# manual mark-paid with a typed reference - seam (b) uncrossed). Reads stay
# under the IsAuthenticated default; the record endpoints are Finance/Admin
# (ledger.LEDGER_EDIT_ROLES), enforced deny-before-write here.

def _ledger_cycle(request):
    return (_parse_month(request.query_params.get('cycle'))
            or timezone.now().date().replace(day=1))


def _ledger_date(value):
    """Parse an inbound 'YYYY-MM-DD' date, or None when blank. LOUD ValueError
    on a present-but-malformed value (never silently dropped)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        return datetime.strptime(str(value).strip(), '%Y-%m-%d').date()
    except ValueError:
        raise ValueError('Not a valid date (expected YYYY-MM-DD): %r' % (value,))


class LedgerIndexView(APIView):
    """GET ?cycle=YYYY-MM -> the KPI row (paid / pending / partial + TDS-due +
    GST-awaiting + money totals) + one row per payout batch settling in the
    cycle + the list-filter counts. `can_edit` mirrors the server gate
    (Finance/Admin)."""

    def get(self, request):
        cycle = _ledger_cycle(request)
        payload = ledger.index(cycle)
        payload['can_edit'] = ledger.can_edit(request.user)
        return Response(payload)


class LedgerRecordPaymentView(APIView):
    """POST -> record a payment made OUTSIDE the platform against a batch
    (Finance/Admin; ledger.LEDGER_EDIT_ROLES). Audited by the service. A missing
    batch is 404; a domain violation (DRAFT batch / missing reference / bad
    amount) is a LOUD 400. Executes no payment - records a fact (seam (b))."""

    def post(self, request, pk):
        if not ledger.can_edit(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may record a payment '
                           'ledger entry.'},
                status=status.HTTP_403_FORBIDDEN)
        try:
            row = ledger.record_payment(
                pk,
                status=request.data.get('status'),
                amount_paid=request.data.get('amount_paid'),
                payment_reference=request.data.get('payment_reference', ''),
                paid_on=_ledger_date(request.data.get('paid_on')),
                notes=request.data.get('notes', ''),
                actor=request.user)
        except KeyError:
            return Response({'detail': 'No such payout batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row)


class LedgerResetPaymentView(APIView):
    """POST {reason} -> LEDGER-RESET-1: a WRONG payment record (a typo, a
    transfer recorded out of order, a bounced transfer) goes back to pending,
    audited with the reason (ledger.reset_payment); then each transfer is
    recorded again. Finance/Admin (ledger.LEDGER_EDIT_ROLES). The TDS and GST
    facts are untouched. Returns the refreshed row."""

    def post(self, request, pk):
        if not ledger.can_edit(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may reset a payment '
                           'record.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            row = ledger.reset_payment(pk, reason=data.get('reason', ''),
                                       actor=request.user)
        except KeyError:
            return Response({'detail': 'No such payout batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row)


class LedgerRecordTdsView(APIView):
    """POST -> record that the TDS we deducted on a batch was deposited to the
    government (Finance/Admin). Audited. 404 / LOUD 400 as above."""

    def post(self, request, pk):
        if not ledger.can_edit(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may record a TDS deposit.'},
                status=status.HTTP_403_FORBIDDEN)
        try:
            row = ledger.record_tds_deposit(
                pk,
                deposited_on=_ledger_date(request.data.get('deposited_on')),
                challan_ref=request.data.get('challan_ref', ''),
                actor=request.user)
        except KeyError:
            return Response({'detail': 'No such payout batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row)


class LedgerRecordGstView(APIView):
    """POST -> record that a GST-registered partner deposited their GST for a
    period (Finance/Admin). Audited. A non-GST partner is a LOUD 400."""

    def post(self, request, pk):
        if not ledger.can_edit(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may record a GST deposit.'},
                status=status.HTTP_403_FORBIDDEN)
        try:
            row = ledger.record_gst_deposit(
                pk,
                gst_period=request.data.get('gst_period', ''),
                actor=request.user)
        except KeyError:
            return Response({'detail': 'No such payout batch.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row)


# ---------------------------------------------------------------------------
# GAP-S5a R1 (D-61) - cancellations and recoveries. The index is a read (any
# signed-in role); recording a cancellation is the closure write tier
# (recoveries.RECOVERY_RECORD_ROLES); settling / writing off is the Finance
# tier (recoveries.RECOVERY_SETTLE_ROLES). Deny-before-write, audited by
# the service; KeyError -> 404, ValueError -> LOUD 400 (the same shape as
# the ledger views). Nothing here moves money: a cancellation holds a
# record or opens a claim; a settlement records a fact.
# ---------------------------------------------------------------------------

def _recovery_cycle(request):
    """The cycle a recovery NETS in (D-46) - read with the reports' own
    `?cycle=` parser, one implementation, no second date grammar."""
    return _report_cycle(request)


class RecoveryIndexView(APIView):
    """GET /recoveries/?cycle=YYYY-MM[&partner=&insurer=&product=] -> the
    cycle's recoveries (the cycle they NET in, D-46), totals summed in
    Python, and the choice vocabularies the screen renders from."""

    def get(self, request):
        payload = recoveries.index(_recovery_cycle(request),
                                   _report_filters(request))
        payload['can_record'] = recoveries.can_record(request.user)
        payload['can_settle'] = recoveries.can_settle(request.user)
        return Response(payload)


class CancellationRecordView(APIView):
    """POST /recoveries/cancellations/ {policy_id, cancelled_on, source,
    reference?, note?, insurer_recovered_amount?} -> the recovery row."""

    def post(self, request):
        if not recoveries.can_record(request.user):
            return Response(
                {'detail': 'Only Operations, Finance and Admin may record a '
                           'cancellation.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            row = recoveries.record_cancellation(
                data.get('policy_id'),
                cancelled_on=data.get('cancelled_on'),
                source=data.get('source'),
                reference=data.get('reference', ''),
                note=data.get('note', ''),
                insurer_recovered_amount=data.get('insurer_recovered_amount'),
                actor=request.user)
        except KeyError:
            return Response({'detail': 'No such policy.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row, status=status.HTTP_201_CREATED)


class RecoverySettleDirectView(APIView):
    """POST /recoveries/<pk>/settle-direct/ {settled_on, reference, note?}"""

    def post(self, request, pk):
        if not recoveries.can_settle(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may settle a recovery.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            row = recoveries.settle_direct(
                pk, settled_on=data.get('settled_on'),
                reference=data.get('reference', ''),
                note=data.get('note', ''), actor=request.user)
        except KeyError:
            return Response({'detail': 'No such recovery.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row)


class RecoveryWriteOffView(APIView):
    """POST /recoveries/<pk>/write-off/ {note}"""

    def post(self, request, pk):
        if not recoveries.can_settle(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may write off a recovery.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        try:
            row = recoveries.write_off(pk, note=data.get('note', ''),
                                       actor=request.user)
        except KeyError:
            return Response({'detail': 'No such recovery.'},
                            status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(row)


# ---------------------------------------------------------------------------
# ADJ-1 (D-39): partner adjustments. Every role may VIEW; the writes are
# per-action gated by the service (raise = Ops/Finance/Admin; sign = the
# step's role; archive = Admin) and audited there. Nothing here sends or
# pays (seam (b)); the figures are derived at the run site (seam (a)).
# ---------------------------------------------------------------------------

def _adjustment_body(request):
    """The parsed body as a mapping; a JSON list / scalar body is refused
    LOUDLY (a refuter got a 500 out of `[]`)."""
    data = request.data
    if not hasattr(data, 'get'):
        raise adjustments.AdjustmentError('Request body must be a JSON object.')
    return data


def _adjustment_errors(fn):
    """KeyError -> 404; NotAuthorized -> 403; any other AdjustmentError /
    ValueError -> LOUD 400 in the service's own words."""
    def run():
        try:
            return fn()
        except KeyError:
            return Response({'detail': 'No such adjustment.'},
                            status=status.HTTP_404_NOT_FOUND)
        except adjustments.NotAuthorized as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return run()


class AdjustmentIndexView(APIView):
    """GET ?cycle=YYYY-MM[&status=&partner=&q=&mine=1] -> the cycle's summary
    strip + rows + this user's write flags. POST -> create a DRAFT."""

    def get(self, request):
        def fn():
            return Response(adjustments.index(
                request.query_params.get('cycle')
                or timezone.now().date().replace(day=1),
                user=request.user,
                status=request.query_params.get('status') or None,
                partner_id=request.query_params.get('partner') or None,
                q=(request.query_params.get('q') or '').strip(),
                mine=str(request.query_params.get('mine', '')).lower()
                in ('1', 'true', 'yes')))
        return _adjustment_errors(fn)

    def post(self, request):
        def fn():
            d = _adjustment_body(request)
            entry = adjustments.create_draft(
                request.user, d.get('partner_id'), d.get('cycle_month'),
                d.get('kind'), d.get('gross_amount'), d.get('reason'),
                linked_policy_no=d.get('linked_policy_no', ''),
                evidence_ref=d.get('evidence_ref', ''))
            return Response(adjustments.detail(entry.pk, request.user),
                            status=status.HTTP_201_CREATED)
        return _adjustment_errors(fn)


class AdjustmentDetailView(APIView):
    """GET -> the entry with its timeline and this user's actions.
    PATCH -> edit a DRAFT (the figures re-derive from the new gross)."""

    EDITABLE = ('partner_id', 'cycle_month', 'kind', 'gross_amount', 'reason',
                'evidence_ref', 'linked_policy_no')

    def get(self, request, pk):
        return _adjustment_errors(
            lambda: Response(adjustments.detail(pk, request.user)))

    def patch(self, request, pk):
        def fn():
            body = _adjustment_body(request)
            fields = {k: body.get(k) for k in self.EDITABLE if k in body}
            adjustments.update_draft(pk, request.user, **fields)
            return Response(adjustments.detail(pk, request.user))
        return _adjustment_errors(fn)


class AdjustmentSubmitView(APIView):
    def post(self, request, pk):
        def fn():
            body = _adjustment_body(request) if request.data else {}
            adjustments.submit(pk, request.user, note=body.get('note', ''))
            return Response(adjustments.detail(pk, request.user))
        return _adjustment_errors(fn)


class AdjustmentDecideView(APIView):
    def post(self, request, pk):
        def fn():
            body = _adjustment_body(request)
            adjustments.decide(pk, request.user, body.get('decision'),
                               note=body.get('note', ''))
            return Response(adjustments.detail(pk, request.user))
        return _adjustment_errors(fn)


class AdjustmentArchiveView(APIView):
    def post(self, request, pk):
        def fn():
            adjustments.archive(pk, request.user)
            return Response(adjustments.detail(pk, request.user))
        return _adjustment_errors(fn)
