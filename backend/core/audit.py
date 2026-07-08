"""M10 audit-log READ service (spec UI_STRUCTURE screen 13).

A pure read over the append-only `models.AuditLog` table: the filtering, the
role gate, the facet aggregation and the page-size limits live here as the
SINGLE SOURCE the HTTP view marshals - the view never redeclares them (mirrors
how recon.can_release / RELEASE_ROLES single-sources the reconciliation-release
gate). NOTHING here writes, computes money, or imports engine.py:

  (a) BLESSED CALC - untouched: no figure is computed or recomputed; before/
      after snapshots are read back verbatim (money stays the recorded exact-
      decimal string, never reformatted as a live figure).
  (b) EXTERNAL SENDS - none: this is an internal read.
  (c) REAL DATA - the view reads whatever AuditLog holds; the seed writes only
      synthetic rows.

SCOPE HONESTY: AuditLog TODAY holds ONLY approval-workflow events (approvals.py
is the sole writer - approval_enqueue / approval_approve / approval_reject /
approval_send_back / approval_edit on entity_type='CommissionRecord').
Reconciliation / ingestion / grid / config writes are NOT yet mirrored here;
broadening that write coverage is a documented follow-up, not this read.

VIEW GATE (session 18, user-confirmed): the full cross-entity audit trail is a
compliance surface - ADMIN + FINANCE may view it; Operations / Viewer are a LOUD
403 (deny-by-default, before any row is read). This is the parallel of the
Finance/Admin recon-release gate: the server is the enforcement point, the UI
gate (nav visibility + route guard, keyed on useAuth().role) only mirrors it.
"""
from datetime import datetime

from django.db.models import Count

from core import models

# The roles permitted to view the audit log (single source; the view imports
# this, and the frontend nav/route gate mirrors it - keep the two in step).
VIEW_ROLES = (models.Role.ADMIN, models.Role.FINANCE)

# Pagination: the append-only log grows UNBOUNDED, so the endpoint always pages
# (never fetch-all). Default 50; a caller may request a different page_size, but
# it is clamped to [1, MAX_PAGE_SIZE] so no request can pull the whole table.
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

# Sentinel actor value: filter the system-initiated (NULL actor) rows.
SYSTEM_ACTOR = 'system'


def can_view(user):
    """True if `user` may view the audit log (Admin / Finance). An
    unauthenticated user can never view it."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in VIEW_ROLES)


def _parse_date(value):
    """A 'YYYY-MM-DD' date bound. Raises ValueError on anything else so the view
    can surface a LOUD 400 (a silently-ignored bad filter would mislead a
    reviewer about the scope they are looking at)."""
    return datetime.strptime(str(value).strip(), '%Y-%m-%d').date()


def apply_filters(qs, params):
    """AND-combine the optional filters onto `qs` (a base AuditLog queryset).

    Filters: action (exact), entity_type (exact), entity_id (exact),
    actor (username; the sentinel 'system' -> NULL actor), since / until
    (inclusive date bounds on the timestamp's local date). A malformed date
    raises ValueError (the view maps it to a 400)."""
    action = (params.get('action') or '').strip()
    if action:
        qs = qs.filter(action=action)

    entity_type = (params.get('entity_type') or '').strip()
    if entity_type:
        qs = qs.filter(entity_type=entity_type)

    entity_id = (params.get('entity_id') or '').strip()
    if entity_id:
        qs = qs.filter(entity_id=entity_id)

    actor = (params.get('actor') or '').strip()
    if actor:
        if actor == SYSTEM_ACTOR:
            qs = qs.filter(actor__isnull=True)
        else:
            qs = qs.filter(actor__username=actor)

    since = (params.get('since') or '').strip()
    if since:
        qs = qs.filter(timestamp__date__gte=_parse_date(since))

    until = (params.get('until') or '').strip()
    if until:
        qs = qs.filter(timestamp__date__lte=_parse_date(until))

    return qs


def facets():
    """Distinct values (with counts) the UI's filter controls offer, computed
    over the WHOLE table (not the filtered scope) so the dropdowns stay stable
    as filters narrow the rows - the same "counts over full scope" convention
    the payout / recon segmented filters use. `system_count` is the number of
    NULL-actor (system) rows, so the UI can offer a 'system' actor option only
    when such rows exist."""
    qs = models.AuditLog.objects.all()

    def tally(field):
        return [{'value': row[field], 'count': row['n']}
                for row in (qs.values(field).order_by(field)
                            .annotate(n=Count('id')))
                if row[field] is not None]

    return {
        'actions': tally('action'),
        'entity_types': tally('entity_type'),
        'actors': tally('actor__username'),
        'system_count': qs.filter(actor__isnull=True).count(),
    }
