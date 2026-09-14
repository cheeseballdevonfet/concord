"""ADJ-1 build note 4 (D-39, s109 follow-on 7): WHERE a RELEASED partner
adjustment prints, and the two writers that link it to the payout batch
that printed it.

Deliberately a module of its own, importing `models` and nothing else. The
payout builders (`invoices.py`) and the ledger (`ledger.py`) read this
module, not `adjustments.py`: that service imports `calc_runs` (the engine
run site) and `approvals`, so importing it from a document builder would
load engine.py into a downstream service's process - the reach the seam-(a)
pin exists to prevent, even though the pin itself reads source text. The
service re-exports every name here so the adjustments API stays one.

THE SELECTION (the recoveries R2 shape). An entry belongs to its own cycle
and prints on the NEXT payout batch GENERATED for its partner on or after
that cycle - RELEASED, not yet on a batch, cycle_month <= the batch month,
oldest cycle first. When its own cycle's batch has already left it CARRIES
(its line then names its cycle: 'Adjustment - Reward (for June 2026)');
it is never stranded and never dropped. The same selection backs the live
projection, both documents and generate_batch, so they cannot disagree.

THE LINK is the persisted fact: `AdjustmentEntry.payout_batch`, set ONLY by
`apply_to_batch` from `invoices.generate_batch` inside its transaction,
after `unapply_from_batch` re-opened this batch's earlier lines (a
re-generate re-selects). Both are audited per row. The store repeats the
rule (a batch link only on a RELEASED entry) and PROTECTs the batch.

THE LINE'S MONEY joins the batch's four totals (invoices._totals): an
adjustment IS additional referral fee, so its gross is taxable value, its
GST and TDS are inside the document's GST and TDS, and its net is inside
the net payable - the shape of finance's own July sheet, where the
adjustment rows sit under the policy rows and foot into the same totals.
Nothing here derives a figure: the entry's stored gross / GST / TDS / net
(calc_runs.adjustment_figures, the blessed back-half) are read as stored.
"""
from decimal import Decimal

from core import models
from core.models import AdjustmentKind, AdjustmentStatus

ZERO = Decimal('0')

# The two AuditLog actions this module writes (on behalf of
# invoices.generate_batch); adjustments.ADJUSTMENT_AUDIT_ACTIONS lists them
# with the service's own five.
LINE_AUDIT_ACTIONS = ('adjustment_applied', 'adjustment_unapplied')

# Every field a before/after snapshot carries (the service's audit shape).
SNAPSHOT_FIELDS = ('cycle_month', 'partner_id', 'kind', 'gross_amount',
                   'gst_registered', 'gst_pct', 'gst_amount', 'final_referral',
                   'tds_basis', 'tds_pct', 'tds_amount', 'net_payable',
                   'linked_policy_id', 'linked_policy_no', 'reason',
                   'evidence_ref', 'status', 'current_step', 'raised_by_id',
                   'payout_batch_id')


def snapshot(entry):
    out = {}
    for f in SNAPSHOT_FIELDS:
        v = getattr(entry, f)
        out[f] = str(v) if isinstance(v, Decimal) or hasattr(v, 'isoformat') else v
    return out


def audit_row(actor, action, entry, before, after):
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=action, entity_type='AdjustmentEntry', entity_id=str(entry.pk),
        before_values=before, after_values=after)


def _money(v):
    return None if v is None else str(v)


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def _released_unprinted(partner_id, cycle, lock=False):
    """The partner's RELEASED entries not yet on any payout batch, due on or
    before `cycle`, oldest cycle first then by id - the order the lines
    print in. `lock=True` takes a row lock (inside generate_batch's
    transaction) so two generates for the same partner in two cycles
    cannot both print one entry: the second waits, then sees the link.
    A real lock on PostgreSQL; a no-op on SQLite, where writes serialise."""
    qs = (models.AdjustmentEntry.objects
          .filter(partner_id=partner_id, status=AdjustmentStatus.RELEASED,
                  payout_batch__isnull=True, cycle_month__lte=cycle)
          .select_related('partner')
          .order_by('cycle_month', 'id'))
    return qs.select_for_update() if lock else qs


def select_for(partner_id, cycle, open_rows=None):
    """PURE: which RELEASED entries WOULD print on this partner-cycle's
    payout - every unprinted one due on or before the cycle. `open_rows` is
    the optional prefetched per-partner list (open_by_partner); it is
    filtered by partner AND cycle again, so a caller cannot hand it a list
    built for another cycle without the cycle rule still holding."""
    if open_rows is not None:
        return [e for e in open_rows
                if e.partner_id == partner_id
                and (cycle is None or e.cycle_month <= cycle)]
    if partner_id is None or cycle is None:
        return []
    return list(_released_unprinted(partner_id, cycle))


def open_by_partner(cycle):
    """{partner_id: [RELEASED, unprinted entries due on or before cycle,
    oldest first]} in ONE query - for the payout index and the ledger's
    drift map, which must not grow a query per partner."""
    out = {}
    for e in (models.AdjustmentEntry.objects
              .filter(status=AdjustmentStatus.RELEASED,
                      payout_batch__isnull=True, cycle_month__lte=cycle)
              .select_related('partner')
              .order_by('cycle_month', 'id')):
        out.setdefault(e.partner_id, []).append(e)
    return out


def applied_on(batch, applied_rows=None):
    """The entries a generated batch printed (the persisted fact the frozen
    documents were rendered from). `applied_rows` is the optional
    prefetched {batch_id: [entries]} (applied_by_batch)."""
    if batch is None:
        return []
    if applied_rows is not None:
        return list(applied_rows.get(batch.pk, []))
    return list(models.AdjustmentEntry.objects
                .filter(payout_batch=batch, status=AdjustmentStatus.RELEASED)
                .select_related('partner')
                .order_by('cycle_month', 'id'))


def applied_by_batch(cycle):
    """{batch_id: [entries printed on it, oldest first]} for every batch of
    `cycle`, in ONE query - the payout index and the ledger drift map read
    a generated batch's persisted lines from this, never per row."""
    out = {}
    for e in (models.AdjustmentEntry.objects
              .filter(payout_batch__month=cycle,
                      status=AdjustmentStatus.RELEASED)
              .select_related('partner')
              .order_by('cycle_month', 'id')):
        out.setdefault(e.payout_batch_id, []).append(e)
    return out


def adjustments_total(entries):
    """The Python-summed NET of the entries (foot to the paise - never a DB
    Sum()). The four-column foot is invoices._totals' job."""
    return sum((e.net_payable for e in entries if e.net_payable is not None),
               ZERO)


def advice_line_label(entry, cycle=None):
    """The line the advice prints for an entry: 'Adjustment - Reward', with
    the entry's OWN cycle named when it prints on a later cycle's payout
    ('Adjustment - Reward (for June 2026)'). ONE source - the documents,
    the exports, the audit row and the screen all render this string."""
    label = 'Adjustment - %s' % AdjustmentKind(entry.kind).label
    if cycle is not None and entry.cycle_month != cycle:
        label += ' (for %s)' % entry.cycle_month.strftime('%B %Y')
    return label


def unapplied_for(batch, open_rows=None):
    """PAY-1 drift, the adjustments leg: RELEASED entries of the batch's
    partner that would print on it and are not on it - an entry released
    AFTER the batch was footed leaves the frozen advice a line short, which
    is stale in exactly the way a moved member is. The caller decides
    whether a re-generate is still possible (a sent / paid / settled batch
    cannot be re-footed - such an entry CARRIES to the next payout)."""
    if batch is None:
        return []
    return select_for(batch.partner_id, batch.month, open_rows)


# ---------------------------------------------------------------------------
# Writes - invoices.generate_batch is the ONLY caller, inside its transaction
# ---------------------------------------------------------------------------

def unapply_from_batch(batch, actor=None):
    """Unlink everything `batch` printed (a re-generate re-selects from the
    released set as it stands now). Audited per row. Returns the count."""
    n = 0
    for e in applied_on(batch):
        before = snapshot(e)
        e.payout_batch = None
        e.save(update_fields=['payout_batch', 'updated_at'])
        audit_row(actor, 'adjustment_unapplied', e, before,
                  dict(snapshot(e), batch_id=batch.pk,
                       reason='payout batch re-generated'))
        n += 1
    return n


def lock_for(partner_id, cycle):
    """The unprinted entries generate_batch WILL print on the partner's
    `cycle` batch, row-locked for the rest of its transaction
    (select_for_update): the set the foot is computed on is the set
    apply_to_batch links, and a concurrent generate of another cycle for
    the same partner waits on the lock and then sees the link. Must run
    inside a transaction."""
    return list(_released_unprinted(partner_id, cycle, lock=True))


def apply_to_batch(batch, actor=None, entries=None):
    """Link the RELEASED, unprinted entries of the batch's partner due on or
    before its month to `batch`: the advice prints each as its own line and
    the batch foots their figures into its four totals. `entries` is the
    row-locked list from lock_for (the default re-selects with the lock).
    Audited per row. Returns the applied list. Must run inside
    generate_batch's transaction, AFTER unapply_from_batch."""
    applied = []
    for e in (entries if entries is not None
              else lock_for(batch.partner_id, batch.month)):
        if e.payout_batch_id is not None:
            continue    # printed by a generate that committed ahead of us
        before = snapshot(e)
        e.payout_batch = batch
        e.save(update_fields=['payout_batch', 'updated_at'])
        audit_row(actor, 'adjustment_applied', e, before,
                  dict(snapshot(e), batch_id=batch.pk,
                       batch_month=batch.month.isoformat(),
                       advice_line=advice_line_label(e, batch.month),
                       gross_amount=_money(e.gross_amount),
                       gst_amount=_money(e.gst_amount),
                       tds_amount=_money(e.tds_amount),
                       net_payable=_money(e.net_payable)))
        applied.append(e)
    return applied
