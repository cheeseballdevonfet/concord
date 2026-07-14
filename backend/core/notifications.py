"""U-8 notifications service (spec UI_STRUCTURE screen 11, M8).

The emit helper + the read (feed / send log) aggregation for the in-app
notification centre. SEAM (b) BY CONSTRUCTION: emit() only ever STAGES a row -
this module builds NO dispatch path (no SMTP, no template render, no send).
Email delivery lands with a future gated-sends sprint; recipient_emails /
recipient_hint only record who a message WOULD reach. Nothing here imports
engine.py or computes money (seam (a) untouched); the read side reformats no
figure.

Placement: emit() is called by the recon / ingestion / approvals SERVICES right
where the domain event happens (mismatch outcome, hold release, batch success /
failure, approval routing) - the single truth of "an event occurred", mirroring
where those services already append their AuditLog rows (U-2). This service owns
the emit / read plumbing; each caller owns its own wording.
"""
from datetime import datetime

from django.db.models import Count
from django.utils import timezone

from core import models

# The feed grows unbounded (like the audit log), so the endpoint always pages -
# never fetch-all. A caller may request a page_size, clamped to [1, MAX].
DEFAULT_PAGE_SIZE = 30
MAX_PAGE_SIZE = 200

# The read-state filter values the feed offers.
READ_UNREAD = 'unread'
READ_READ = 'read'


def emit(kind, title, *, body='', severity=models.NotificationSeverity.INFO,
         entity_type='', entity_id='', commission_record=None,
         recipient_emails=None, recipient_hint='', actor=None):
    """Create ONE STAGED notification for a platform event and return it. STAGED
    by construction - this module builds no dispatch path (seam (b)). `actor`
    None (or an unsaved user) = system-initiated. A None money record is fine:
    run / batch-level events carry provenance via entity_type/entity_id."""
    return models.Notification.objects.create(
        kind=kind,
        severity=severity,
        status=models.NotificationStatus.STAGED,
        title=str(title)[:200],
        body=body or '',
        entity_type=entity_type or '',
        entity_id='' if entity_id in (None, '') else str(entity_id),
        commission_record=commission_record,
        recipient_emails=list(recipient_emails or []),
        recipient_hint=recipient_hint or '',
        actor=actor if getattr(actor, 'pk', None) else None)


def _parse_date(value):
    """A 'YYYY-MM-DD' bound. Raises ValueError on anything else so the view can
    surface a LOUD 400 (a silently-ignored bad filter would mislead a reader
    about the scope they are looking at)."""
    return datetime.strptime(str(value).strip(), '%Y-%m-%d').date()


def apply_filters(qs, params):
    """AND-combine the optional feed filters onto `qs` (a base Notification
    queryset).

    Filters: kind (exact), severity (exact), status (exact), read
    (unread / read), since / until (inclusive date bounds on created_at's local
    date). A malformed date raises ValueError (the view maps it to a 400)."""
    kind = (params.get('kind') or '').strip()
    if kind:
        qs = qs.filter(kind=kind)

    severity = (params.get('severity') or '').strip()
    if severity:
        qs = qs.filter(severity=severity)

    status = (params.get('status') or '').strip()
    if status:
        qs = qs.filter(status=status)

    read = (params.get('read') or '').strip().lower()
    if read == READ_UNREAD:
        qs = qs.filter(read_at__isnull=True)
    elif read == READ_READ:
        qs = qs.filter(read_at__isnull=False)

    since = (params.get('since') or '').strip()
    if since:
        qs = qs.filter(created_at__date__gte=_parse_date(since))

    until = (params.get('until') or '').strip()
    if until:
        qs = qs.filter(created_at__date__lte=_parse_date(until))

    return qs


def facets():
    """Distinct kinds / severities / statuses (with counts) for the feed's
    filter controls, plus the unread + staged totals the header + the nav badge
    read. Computed over the WHOLE table (not the filtered scope) so the controls
    stay stable as filters narrow the rows (the audit / payout convention)."""
    qs = models.Notification.objects.all()

    def tally(field):
        return [{'value': row[field], 'count': row['n']}
                for row in (qs.values(field).order_by(field)
                            .annotate(n=Count('id')))
                if row[field]]

    return {
        'kinds': tally('kind'),
        'severities': tally('severity'),
        'statuses': tally('status'),
        'total': qs.count(),
        'unread': qs.filter(read_at__isnull=True).count(),
        'staged': qs.filter(status=models.NotificationStatus.STAGED).count(),
    }


def mark_read(notification, read=True):
    """Set / clear a notification's read_at (the feed acknowledgement).
    Idempotent - re-marking an already-read row keeps its first-read timestamp.
    Returns the row. NOT audited: a read toggle is not a compliance / money
    event (AuditLog stays reserved for those)."""
    if read and notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=['read_at'])
    elif not read and notification.read_at is not None:
        notification.read_at = None
        notification.save(update_fields=['read_at'])
    return notification


def mark_all_read():
    """Mark every currently-unread notification read. Returns the number
    changed. A bulk acknowledgement, not a compliance event (unaudited)."""
    return (models.Notification.objects
            .filter(read_at__isnull=True)
            .update(read_at=timezone.now()))
