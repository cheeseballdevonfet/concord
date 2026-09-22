"""PARTNER-PORTAL-1 (s110): the partner-facing read services + the one
partner write, an adjustment REQUEST.

WHAT A PARTNER SEES - the money rule, stated once and enforced here:
  * their OWN book facts (their policies' counts and premiums - data they
    supplied), and
  * the PERSISTED figures of a GENERATED payout batch plus its FROZEN
    documents (the exact artifacts BeyondSure prepared for them), and
  * their RELEASED adjustment lines (the ones that print on a payout).
NEVER a live computed figure nobody signed, never a hold reason's internal
wording, never another partner's anything - every query in this module is
keyed on the ONE partner the caller's login is linked to, and the route
sweep in tests_portal proves no other endpoint answers a portal account.

THE TICKET is the one partner WRITE: it asks in words, it never edits
money. Ops answers it (audited); an amount actually owed is raised as an
AdjustmentEntry through its own approval chain, exactly as before.
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core import adjustments, documents, models

ZERO = Decimal('0.00')

# Audit vocabulary (audit actor set; the audit screen renders these).
TICKET_RAISED = 'portal_ticket_raised'
TICKET_RESOLVED = 'portal_ticket_resolved'

# Who ANSWERS a partner's request: the same people who raise adjustments
# (single source - the answer often IS "an adjustment will be raised").
TICKET_RESOLVE_ROLES = adjustments.ADJUSTMENT_RAISE_ROLES

# Statement documents a partner may fetch: the FROZEN artifacts only.
DOC_KIND_BY_SLUG = {
    'mis': models.DocumentKind.PARTNER_MIS,
    'invoice': models.DocumentKind.PAYOUT_ADVICE,
    'signed': models.DocumentKind.PARTNER_INVOICE,
}

# Batch statuses whose figures a partner may see: a document exists
# (mirrors invoices._DOCS_BUILT_STATUSES deliberately by MEANING - the
# built set is "a frozen artifact exists to serve").
_VISIBLE_BATCH_STATUSES = (
    models.PayoutBatchStatus.GENERATED,
    models.PayoutBatchStatus.STAGED,
    models.PayoutBatchStatus.SENT,
    models.PayoutBatchStatus.PAID,
)


def _cycle_label(cycle):
    return cycle.strftime('%B %Y')


def _money(value):
    return None if value is None else str(value)


def _visible_batches(partner):
    """The partner's built batches, newest run per cycle."""
    rows = (models.PayoutBatch.objects
            .filter(partner=partner, status__in=_VISIBLE_BATCH_STATUSES)
            .order_by('month', 'run_no'))
    by_cycle = {}
    for b in rows:
        by_cycle[b.month] = b          # later run wins
    return by_cycle


def _statement_block(batch, entry, docs):
    """The partner-facing view of ONE built batch: persisted totals + the
    ledger's payment state + which frozen documents exist."""
    paid_status = (entry.payment_status
                   if entry is not None else models.LedgerPaymentStatus.PENDING)
    return {
        'batch_id': batch.pk,
        'run_no': batch.run_no,
        'net_payable': _money(batch.total_net_payable),
        'recovered': _money(batch.total_recovered),
        'amount_payable': _money(batch.amount_payable),
        'paid_status': paid_status,
        'paid_status_label': models.LedgerPaymentStatus(paid_status).label,
        'amount_paid': _money(entry.amount_paid) if entry is not None else None,
        'paid_on': (entry.paid_on.isoformat()
                    if entry is not None and entry.paid_on else None),
        'documents': docs,
    }


def summary(partner):
    """The partner's own overview, per cycle: their book facts always, the
    payout figures only once a batch is BUILT for that cycle."""
    per_cycle = {}
    rows = (models.Policy.objects
            .filter(partner=partner, ingestion_batch__isnull=False)
            .values_list('ingestion_batch__cycle_month', 'product',
                         'net_premium'))
    for cycle, product, net in rows:
        c = per_cycle.setdefault(cycle, {
            'policies': 0, 'net_premium': ZERO, 'by_product': {}})
        c['policies'] += 1
        if net is not None:
            c['net_premium'] += net
        label = models.ProductLine(product).label
        c['by_product'][label] = c['by_product'].get(label, 0) + 1

    batches = _visible_batches(partner)
    entries = {e.batch_id: e for e in models.PaymentLedgerEntry.objects
               .filter(batch__partner=partner)}
    cycles = []
    for cycle in sorted(set(per_cycle) | set(batches), reverse=True):
        c = per_cycle.get(cycle, {'policies': 0, 'net_premium': ZERO,
                                  'by_product': {}})
        batch = batches.get(cycle)
        statement = None
        if batch is not None:
            docs = {slug: documents.latest_for_batch(batch, kind) is not None
                    for slug, kind in DOC_KIND_BY_SLUG.items()}
            statement = _statement_block(batch, entries.get(batch.pk), docs)
        cycles.append({
            'cycle': cycle.isoformat(),
            'cycle_label': _cycle_label(cycle),
            'policies': c['policies'],
            'net_premium_total': str(c['net_premium']),
            'by_product': c['by_product'],
            'statement': statement,
        })
    open_tickets = models.AdjustmentTicket.objects.filter(
        partner=partner, status=models.TicketStatus.OPEN).count()
    return {
        'partner': {'id': partner.pk, 'name': partner.name,
                    'partner_code': partner.partner_code},
        'cycles': cycles,
        'policies_total': sum(c['policies'] for c in cycles),
        'open_tickets': open_tickets,
    }


def statement_document(partner, cycle, slug):
    """The FROZEN document bytes for the partner's own built batch of
    `cycle` - the artifact BeyondSure prepared, never a live re-derivation.
    LOUD ValueError when there is nothing (yet) to hand out."""
    kind = DOC_KIND_BY_SLUG.get(slug)
    if kind is None:
        raise ValueError('Unknown document %r - one of: %s.'
                         % (slug, ', '.join(sorted(DOC_KIND_BY_SLUG))))
    batch = _visible_batches(partner).get(cycle)
    if batch is None:
        raise ValueError('No payout statement has been prepared for %s yet.'
                         % _cycle_label(cycle))
    doc = documents.latest_for_batch(batch, kind)
    if doc is None:
        raise ValueError('That document is not available for %s yet.'
                         % _cycle_label(cycle))
    return doc


def adjustments_for(partner):
    """The partner's RELEASED adjustment lines - the ones that print on a
    payout. Drafts and in-chain entries are internal until released."""
    rows = (models.AdjustmentEntry.objects
            .filter(partner=partner,
                    status=models.AdjustmentStatus.RELEASED)
            .order_by('-id'))
    return [{
        'id': e.pk,
        'cycle_label': _cycle_label(e.cycle_month),
        'kind_label': models.AdjustmentKind(e.kind).label,
        'reason': e.reason,
        'gross': _money(e.gross_amount),
        'gst': _money(e.gst_amount),
        'tds': _money(e.tds_amount),
        'net': _money(e.net_payable),
    } for e in rows]


# --- tickets ---------------------------------------------------------------

def _ticket_row(t):
    return {
        'id': t.pk,
        'partner': t.partner.name,
        'partner_id': t.partner_id,
        'subject': t.subject,
        'body': t.body,
        'linked_policy_no': t.linked_policy_no or None,
        'status': t.status,
        'status_label': models.TicketStatus(t.status).label,
        'resolution_note': t.resolution_note or None,
        'resolved_by': (t.resolved_by.get_full_name()
                        or t.resolved_by.username) if t.resolved_by_id else None,
        'resolved_at': t.resolved_at.isoformat() if t.resolved_at else None,
        'created_at': t.created_at.isoformat(),
    }


def tickets_for(partner):
    return [_ticket_row(t) for t in
            models.AdjustmentTicket.objects
            .filter(partner=partner).select_related('partner', 'resolved_by')]


@transaction.atomic
def raise_ticket(partner, actor, subject, body, linked_policy_no=''):
    """The partner's adjustment REQUEST: words only, audited, no money
    field anywhere on it. LOUD ValueError on a blank/oversize input."""
    subject = (subject or '').strip()
    body = (body or '').strip()
    policy_no = (linked_policy_no or '').strip()
    if not 3 <= len(subject) <= 200:
        raise ValueError('The subject must be 3-200 characters.')
    if not 10 <= len(body) <= 1000:
        raise ValueError(
            'Describe the request in 10-1000 characters - what happened, '
            'and what you believe is owed or wrong.')
    if len(policy_no) > 100:
        raise ValueError('The policy number is too long (100 characters max).')
    t = models.AdjustmentTicket.objects.create(
        partner=partner, created_by=actor, subject=subject, body=body,
        linked_policy_no=policy_no)
    models.AuditLog.objects.create(
        actor=actor, action=TICKET_RAISED,
        entity_type='AdjustmentTicket', entity_id=str(t.pk),
        before_values=None,
        after_values={'partner': partner.name, 'subject': subject,
                      'linked_policy_no': policy_no or None,
                      'status': t.status})
    return _ticket_row(t)


def can_resolve_tickets(user):
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in TICKET_RESOLVE_ROLES)


def tickets_for_ops(limit=200):
    """The ops view: OPEN tickets first (oldest first - the queue), then
    the answered ones newest first, capped."""
    open_rows = (models.AdjustmentTicket.objects
                 .filter(status=models.TicketStatus.OPEN)
                 .select_related('partner', 'resolved_by').order_by('id'))
    done_rows = (models.AdjustmentTicket.objects
                 .exclude(status=models.TicketStatus.OPEN)
                 .select_related('partner', 'resolved_by').order_by('-id'))
    rows = list(open_rows) + list(done_rows[:limit])
    return [_ticket_row(t) for t in rows]


@transaction.atomic
def resolve_ticket(ticket_id, actor, resolved, note):
    """Answer a partner's request: RESOLVED or DECLINED, with the answer in
    words (mandatory - a partner never receives a bare no). Audited. The
    answer moves NO money: an amount actually owed is raised as an
    AdjustmentEntry through its own chain."""
    if not can_resolve_tickets(actor):
        raise PermissionError(
            'Only Operations, Finance and Admin may answer a partner '
            'request.')
    note = (note or '').strip()
    if not 3 <= len(note) <= 500:
        raise ValueError(
            'An answer of 3-500 characters is required - the partner reads '
            'it verbatim on their portal.')
    t = (models.AdjustmentTicket.objects.select_for_update()
         .select_related('partner').filter(pk=ticket_id).first())
    if t is None:
        raise KeyError(ticket_id)
    if t.status != models.TicketStatus.OPEN:
        raise ValueError('This request was already answered (%s).'
                         % models.TicketStatus(t.status).label)
    before = {'status': t.status, 'resolution_note': None}
    t.status = (models.TicketStatus.RESOLVED if resolved
                else models.TicketStatus.DECLINED)
    t.resolution_note = note
    t.resolved_by = actor
    t.resolved_at = timezone.now()
    t.save(update_fields=['status', 'resolution_note', 'resolved_by',
                          'resolved_at', 'updated_at'])
    models.AuditLog.objects.create(
        actor=actor, action=TICKET_RESOLVED,
        entity_type='AdjustmentTicket', entity_id=str(t.pk),
        before_values=before,
        after_values={'status': t.status, 'resolution_note': note,
                      'partner': t.partner.name})
    return _ticket_row(t)
