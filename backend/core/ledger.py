"""E5 accounting-ledger service (engine-free).

A per-payout COMPLIANCE LEDGER that RECORDS what happened to each partner payout
AFTER approval - was the payment made, was the TDS we deducted deposited to the
government, did the GST-registered partner deposit their GST. It gives finance a
defensible, auditable close-the-loop record.

Seams (all uncrossed here):
  (a) BLESSED CALC - untouched. Every amount is READ from the already-computed
      PayoutBatch totals; nothing is recomputed and engine.py is deliberately
      NOT imported (the no-engine-import test asserts it). Totals summed in
      PYTHON, never DB Sum() (GAP-S1d).
  (b) EXTERNAL SENDS - untouched. A recorded payment is a manual 'mark paid'
      with a reference finance TYPES IN; the platform EXECUTES no NEFT / direct
      payout and dispatches nothing. Payment EXECUTION is the Phase-2
      direct-payout epic and stays seam (b), explicitly OUT of scope.
  (c) REAL DATA - build + test on SYNTHETIC data only.

The unit is a PayoutBatch (one batch settles as one payment). A held policy is
never a batch member (invoices.generate_batch excludes it), so a batch net is
always a real, footed figure - NO SILENT WRONG PAYOUT extends here: a payment is
never recorded against a fabricated / DRAFT (NULL-total) batch.
"""
from datetime import date as _date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from core import models

ZERO = Decimal('0')


# ---------------------------------------------------------------------------
# Single-source role gate (server-enforced at the record views; the UI and the
# permissions matrix mirror it). Recording a payment / TDS / GST fact is a
# money-adjacent compliance action - the same sensitivity tier as invoice
# generation + reconciliation release: Finance / Admin.
# ---------------------------------------------------------------------------
LEDGER_EDIT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)


def can_edit(user):
    """True if `user` may record a payment ledger fact (Finance / Admin). The
    frontend nav + actions mirror this; the server re-enforces."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in LEDGER_EDIT_ROLES)


# The list-filter segments (design: All / Paid / Pending / Partial), keyed off
# the ledger's OWN payment-status vocabulary (LedgerPaymentStatus).
FILTER_ALL = 'all'
FILTER_PAID = 'paid'
FILTER_PENDING = 'pending'
FILTER_PARTIAL = 'partial'
FILTER_SEGMENTS = (FILTER_ALL, FILTER_PAID, FILTER_PENDING, FILTER_PARTIAL)


# ---------------------------------------------------------------------------
# Small helpers (money serialised exactly, never a lossy float / coerced 0).
# ---------------------------------------------------------------------------
def _money(value):
    """Exact-decimal string (or null) - never a lossy float, never a coerced 0."""
    return None if value is None else str(value)


def _sum(objs, attr):
    """Sum a Decimal attribute over objects in PYTHON, skipping NULLs (the
    foot-to-the-paise rule - never a DB Sum())."""
    return sum((getattr(o, attr) for o in objs
                if getattr(o, attr) is not None), ZERO)


def _to_decimal(value):
    """Parse an inbound amount to Decimal; LOUD ValueError on anything unusable.
    Rejects the NaN / Infinity family (a bare Decimal(str) accepts them, then a
    later comparison raises an uncaught InvalidOperation - a 500, not a clean
    400) AND sub-paise precision (>2 dp), which the 2-dp money column would
    silently round on save - a stored-value divergence from the returned /
    audited figure (NO SILENT WRONG PAYOUT). Never a silent 0 / NaN / rounding."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError('An amount is required.')
    try:
        result = Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError('Not a valid amount: %r' % (value,))
    if not result.is_finite():
        raise ValueError('Not a valid amount: %r' % (value,))
    try:
        rounded = result.quantize(Decimal('0.01'))
    except InvalidOperation:
        raise ValueError('Amount is out of range.')
    if result != rounded:
        raise ValueError('An amount may have at most two decimal places '
                         '(paise).')
    return result


def _cycle_label(cycle):
    return cycle.strftime('%B %Y')


def _batch(batch_id):
    batch = (models.PayoutBatch.objects.select_related('partner')
             .filter(pk=batch_id).first())
    if batch is None:
        raise KeyError(batch_id)
    return batch


def _require_computed(batch):
    """LOUD when a batch has no computed totals yet (DRAFT / NULL net): a ledger
    fact is never recorded against an uncomputed batch, and no entry is created
    for one. Generate the payout first."""
    if (batch.status == models.PayoutBatchStatus.DRAFT
            or batch.total_net_payable is None):
        raise ValueError(
            'Cannot record against %s - the batch has no computed totals '
            '(generate the payout first). A ledger fact is never recorded '
            'against a fabricated figure.' % batch.partner.name)


def _entry_for(batch):
    """Get-or-create the ledger entry for a batch, snapshotting the partner's
    GST-registration and seeding constraint-satisfying default deposit statuses
    (a GST partner AWAITS its deposit; a non-GST partner is NA; TDS is PENDING
    when the batch carries any, else NA). The snapshot freezes the compliance
    basis as it stood when the entry was created."""
    gst_reg = bool(batch.partner.gst_registered)
    entry, created = models.PaymentLedgerEntry.objects.get_or_create(
        batch=batch,
        defaults=dict(
            gst_registered=gst_reg,
            gst_deposit_status=(models.GstDepositStatus.AWAITING if gst_reg
                                else models.GstDepositStatus.NA),
            tds_deposit_status=(models.TdsDepositStatus.PENDING
                                if (batch.total_tds or ZERO) > ZERO
                                else models.TdsDepositStatus.NA),
        ))
    return entry, created


def _snapshot(entry):
    """The audited shape of a ledger entry (symmetric before/after key set, so
    the audit-log diff never shows spurious (none) -> X rows)."""
    return {
        'payment_status': entry.payment_status,
        'amount_paid': _money(entry.amount_paid),
        'paid_on': str(entry.paid_on) if entry.paid_on else None,
        'payment_reference': entry.payment_reference,
        # LEDGER-UX-2 item 4: the note travels with the audit row too.
        'notes': entry.notes,
        'tds_deposit_status': entry.tds_deposit_status,
        'tds_deposited_on': (str(entry.tds_deposited_on)
                             if entry.tds_deposited_on else None),
        'tds_challan_ref': entry.tds_challan_ref,
        'gst_deposit_status': entry.gst_deposit_status,
        'gst_period': entry.gst_period,
    }


def _audit(actor, action, entry, before, after):
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=action,
        entity_type='PaymentLedgerEntry', entity_id=str(entry.pk),
        before_values=before, after_values=after)


# ---------------------------------------------------------------------------
# Read projection (the /ledger screen payload; one row per PayoutBatch).
# ---------------------------------------------------------------------------
def _default_tds_status(batch):
    return (models.TdsDepositStatus.PENDING
            if (batch.total_tds or ZERO) > ZERO
            else models.TdsDepositStatus.NA)


def _default_gst_status(partner):
    return (models.GstDepositStatus.AWAITING if partner.gst_registered
            else models.GstDepositStatus.NA)


# ---------------------------------------------------------------------------
# Compliance history (the drawer's recorded-fact timeline).
#
# Assembled from the REAL AuditLog rows THIS service writes - never fabricated;
# an entry with nothing recorded yields []. Emitted in the shared AuditEvent
# shape (payouts.audit_timeline's contract: kind / what / who / when) so the
# drawer renders it with the SAME AuditTimeline component.
#
# It is EMBEDDED in the row rather than fetched client-side from /api/audit/ ON
# PURPOSE: the audit LOG screen is Admin/Finance-gated (audit.VIEW_ROLES) while
# the ledger is open to EVERY authenticated role, so a client-side audit fetch
# would 403 for Operations/Viewer and silently blank the section. Embedding it
# also keeps the client from re-deriving anything - it renders what the server
# recorded. The per-record precedent is payouts.audit_timeline, served
# un-role-gated on /api/payouts/<id>/.
# ---------------------------------------------------------------------------
PAYMENT_RECORDED = 'ledger_payment_recorded'
# LEDGER-UX-1 (s109 follow-on 9): a further transfer on a part-paid payout is
# its OWN action. Before 2026-09-15 a second recording REPLACED the first under
# the same action as a first recording, so the two could not be told apart in
# the trail; now 'recorded' is only ever a first recording (or, in a row
# written before that date, a replacement), and 'added' is a transfer added to
# the total.
PAYMENT_ADDED = 'ledger_payment_added'
# The audited way out of a wrong recording: the payment facts go back to
# pending, with the reason, and the transfers are recorded again.
PAYMENT_RESET = 'ledger_payment_reset'
TDS_RECORDED = 'ledger_tds_recorded'
GST_RECORDED = 'ledger_gst_recorded'
# What scripts/clear_rehearsal_ledger.py writes (D-21): a rehearsal's false
# PAID claim taken back off the ledger. Shown in the trail - without it the
# claim it corrected read as evidence of a payment beside a pending row.
REHEARSAL_CORRECTED = 'LEDGER_REHEARSAL_CORRECTED'

# Every action this service writes (audit.py's scope docstring lists them).
LEDGER_AUDIT_ACTIONS = (PAYMENT_RECORDED, PAYMENT_ADDED, PAYMENT_RESET,
                        TDS_RECORDED, GST_RECORDED)

LEDGER_HISTORY_LABELS = {
    PAYMENT_RECORDED: 'Payment recorded',
    PAYMENT_ADDED: 'Payment added',
    PAYMENT_RESET: 'Payment record reset',
    REHEARSAL_CORRECTED: 'Payment record reset (rehearsal)',
    TDS_RECORDED: 'TDS deposit recorded',
    GST_RECORDED: 'GST deposit recorded',
}
_PAYMENT_WRITES = (PAYMENT_RECORDED, PAYMENT_ADDED)
_PAYMENT_RESETS = (PAYMENT_RESET, REHEARSAL_CORRECTED)


def ref_key(reference):
    """How two payment references are compared: letters and digits only, in
    one case - 'UTR-1', 'utr 1' and 'UTR1' are the same bank transfer."""
    return ''.join(ch for ch in (reference or '').upper() if ch.isalnum())


def _replaced_by(before):
    """True when an audit row's BEFORE snapshot already carried a payment -
    i.e. the row is a recording that REPLACED one (only ever written before
    LEDGER-UX-1: this service now refuses to write it)."""
    return (before or {}).get('payment_status') in models.LEDGER_PAID_STATUSES


# LEDGER-UX-2 item 3: the trail's evidence lines used to print raw
# decimals and ISO dates ('1000.00', '2026-07-25') beside drawer values
# reading '(rupee)1,000.00' and '25 Jul 2026'. The two formatters below
# mirror the drawer's formatMoney / dateLabel so the same fact never
# reads two ways on one screen.
RUPEE = '\u20b9'


def _fmt_amount(value):
    """A trail figure as the drawer prints money: rupee glyph, Indian
    grouping, paise."""
    if value in (None, ''):
        return '(none)'
    d = Decimal(str(value)).quantize(Decimal('0.01'))
    sign = '-' if d < 0 else ''
    q = abs(d)
    whole = int(q)
    paise = int((q - whole) * 100)
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ','.join(groups + [tail])
    return '%s%s%s.%02d' % (sign, RUPEE, s, paise)


def _fmt_date(iso):
    """'2026-07-25' -> '25 Jul 2026' (the drawer's dateLabel)."""
    try:
        return _date.fromisoformat(str(iso)).strftime('%d %b %Y')
    except (TypeError, ValueError):
        return str(iso)


def _payment_detail(action, before, after):
    """One recording's own facts, from the audit row's two snapshots - never
    from the live entry, so a later transfer cannot rewrite an earlier line."""
    total = after.get('amount_paid')
    when = (_fmt_date(after.get('paid_on'))
            if after.get('paid_on') else 'an unrecorded date')
    ref = after.get('payment_reference') or '(none)'
    if action == PAYMENT_ADDED and total is not None:
        prior = Decimal(before.get('amount_paid') or '0')
        return ('%s paid on %s, reference %s - %s recorded in total'
                % (_fmt_amount(Decimal(total) - prior), when, ref,
                   _fmt_amount(total)))
    if _replaced_by(before):
        return ('%s recorded on %s, reference %s, replacing %s (recorded '
                'before 2026-09-15, when a second recording replaced the '
                'first)' % (_fmt_amount(total), when, ref,
                            _fmt_amount(before.get('amount_paid'))))
    return '%s paid on %s, reference %s' % (_fmt_amount(total), when, ref)


def _history_detail(row):
    """The evidence line under a trail event: what was paid or deposited,
    when, and under which reference - or why a payment record was reset."""
    after = row.after_values or {}
    if row.action in _PAYMENT_WRITES:
        return _payment_detail(row.action, row.before_values or {}, after)
    if row.action in _PAYMENT_RESETS:
        return 'Reset to pending: %s' % (
            after.get('reason') or after.get('note') or 'no reason recorded')
    if row.action == TDS_RECORDED:
        on = after.get('tds_deposited_on')
        return 'Challan %s, %s' % (
            after.get('tds_challan_ref') or '(none)',
            ('deposited on %s' % _fmt_date(on)) if on
            else 'deposit date not recorded')
    if row.action == GST_RECORDED:
        return 'Return period %s' % (after.get('gst_period') or '(none)')
    return None


def _history_event(row):
    who = 'System'
    if row.actor_id is not None:
        who = row.actor.get_full_name() or row.actor.username
    what = LEDGER_HISTORY_LABELS.get(row.action, row.action)
    # A part payment says so on its own line: re-reading the trail months later,
    # 'Payment recorded' alone would imply the batch was settled in full.
    if row.action in _PAYMENT_WRITES:
        after = row.after_values or {}
        if after.get('payment_status') == models.LedgerPaymentStatus.PARTIAL:
            what += ' (partial)'
    return {
        'kind': 'ledger',
        'what': what,
        'detail': _history_detail(row),
        'who': who,
        # ONE CLOCK (s102 follow-on 3): the screen slices the ISO text, so a
        # raw UTC datetime here read 07:37 for an event at 13:07 while the
        # decision history beside it read 13:07.
        'when': timezone.localtime(row.timestamp),
    }


def _history_qs(entry_ids):
    ids = [str(i) for i in entry_ids if i is not None]
    if not ids:
        return models.AuditLog.objects.none()
    return (models.AuditLog.objects
            .filter(entity_type='PaymentLedgerEntry', entity_id__in=ids,
                    action__in=tuple(LEDGER_HISTORY_LABELS))
            .select_related('actor')
            .order_by('timestamp', 'id'))


EMPTY_TRAIL = {'events': [], 'transfers': 0, 'replaced': None,
               'ref_keys': frozenset()}


def _trail(entry, rows):
    """The entry's recorded-fact trail from its audit rows (oldest first):
    the drawer events, the transfers recorded since the last reset, the
    references they carried (as ref_key), and the last row that REPLACED a
    recorded payment since the last reset (None when none did).

    Rows older than the entry belong to ANOTHER entry that once had the same
    id (an sqlite table rebuild or a restore can reuse one) and are skipped:
    the audit row of a write is always created after the entry it writes."""
    events, transfers, replaced, keys = [], 0, None, set()
    for row in rows:
        if entry.created_at is not None and row.timestamp < entry.created_at:
            continue
        events.append(_history_event(row))
        if row.action in _PAYMENT_RESETS:
            transfers, replaced, keys = 0, None, set()
        elif row.action in _PAYMENT_WRITES:
            transfers += 1
            key = ref_key((row.after_values or {}).get('payment_reference'))
            if key:
                keys.add(key)
            if row.action == PAYMENT_RECORDED and _replaced_by(
                    row.before_values):
                replaced = row
    return {'events': events, 'transfers': transfers, 'replaced': replaced,
            'ref_keys': frozenset(keys)}


def _trail_map(entries):
    """{entry_id -> trail} for many entries in ONE query (never a per-row
    N+1 across a cycle's batches)."""
    rows_by_id = {}
    for row in _history_qs([e.pk for e in entries]):
        rows_by_id.setdefault(row.entity_id, []).append(row)
    return {e.pk: _trail(e, rows_by_id.get(str(e.pk), [])) for e in entries}


def compliance_trail(entry):
    """The recorded-fact trail for ONE ledger entry (see _trail)."""
    if entry is None:
        return EMPTY_TRAIL
    return _trail(entry, list(_history_qs([entry.pk])))


def compliance_history(entry):
    """The recorded-fact events for ONE ledger entry, oldest-first."""
    return compliance_trail(entry)['events']


def _replaced_reason(entry, trail):
    """LEDGER-UX-1: why NOTHING more may be recorded against a part-paid
    entry whose payment was REPLACED by a second recording before
    2026-09-15 - its recorded total may not be what was paid, and adding a
    transfer to it would build on a figure nobody can vouch for. None when
    that is not the case. The way out is an audited reset."""
    replaced = trail['replaced']
    if (replaced is None or entry is None
            or entry.payment_status != models.LedgerPaymentStatus.PARTIAL):
        return None
    return (
        'This payout\'s part payment was recorded again on %s, before '
        '2026-09-15, when a second recording REPLACED the first instead of '
        'adding to it - so the %s recorded may not be what was paid. Nothing '
        'more is recorded against it: check the bank transfers, reset the '
        'payment record (scripts/reset_ledger_payment.py, audited, with the '
        'reason) and record each transfer again.'
        % (_fmt_date(timezone.localtime(replaced.timestamp).date()),
           _fmt_amount(entry.amount_paid)))


def _drift_map(cycle, batches):
    """PAY-1 / AUD-P1-002: {batch_id: LOUD reason} for every batch in `cycle`
    whose footed figure no longer matches the sheet, derived ONCE for the whole
    cycle (one scope read, one hold derivation) rather than per row.

    The ledger is where a stale batch does its damage: record_payment validates
    amount_paid against `batch.total_net_payable` AT RECORD TIME and never
    re-validates, so a payment settled against a superseded net is simply
    counted as settled. AUD-P1-002 observed exactly that - PAID Rs 62,436.51
    recorded against a partner whose reconciled entitlement was Rs 3,405.92.

    invoices is imported INSIDE the function on purpose: this module's
    module-level namespace stays engine-free (the no-engine-import test), and
    the ledger must never grow a compile-time dependency on the payout
    builders it only reads from."""
    from core import adjustment_lines, invoices, payout_carry, recoveries
    if not batches:
        return {}
    # LATE-RELEASE-1: the SAME per-partner sheet the batches were footed on
    # (payout_carry.sheets - what each payout pays: its own-cycle members
    # plus the policies carried in, minus the ones released after it
    # closed). Re-deriving the scope here with a copy of the rule is how the
    # ledger and the payout screen would disagree about what is stale.
    sheets = payout_carry.sheets(cycle)
    # GAP-S5a R2: every partner's OPEN recoveries in ONE query - the drift
    # leg that says "a recovery would net into this batch and is not in it"
    # must not become a query per row.
    open_recs = recoveries.open_by_partner(cycle)
    # ADJ-1 build note 4: the same for RELEASED, unprinted adjustments (the
    # leg that says "a released adjustment would print on it and does not")
    # and for every batch's printed lines (the set its foot re-derives on).
    # adjustment_lines imports models only - this module stays engine-free
    # even transitively.
    open_adjs = adjustment_lines.open_by_partner(cycle)
    applied_adjs = adjustment_lines.applied_by_batch(cycle)
    members = invoices.members_by_batch(cycle)
    out = {}
    for b in batches:
        sheet = sheets.get(b.partner_id)
        payable = sheet.payable if sheet is not None else []
        # A refused hold plan leaves the partner's rows at their stored
        # figures, exactly as before: the batch then reads stale, LOUDLY.
        plan = None
        if sheet is not None:
            try:
                plan = sheet.hold_plan()
            except ValueError:
                plan = None
        reason = invoices.batch_drift(b, payable,
                                      plan, members=members,
                                      open_recoveries=open_recs.get(
                                          b.partner_id, []),
                                      open_adjustments=open_adjs.get(
                                          b.partner_id, []),
                                      applied_adjustments=applied_adjs)
        if reason is not None:
            out[b.id] = reason
    return out


def _balance(batch, pay_status, amount_paid):
    """The amount payable not yet recorded as paid, or None while the batch
    has no computed figure (never a fake 0). A PAID entry is not assumed to
    be zero: if what was recorded ever differs from the amount payable, the
    difference shows instead of hiding."""
    payable = batch.amount_payable
    if payable is None:
        return None
    if (pay_status in models.LEDGER_PAID_STATUSES
            and amount_paid is not None):
        return payable - amount_paid
    return payable


def _batch_row(batch, entry, trail=None, drift=None):
    """One ledger row for a batch. With no recorded entry yet, the row shows the
    constraint-satisfying DEFAULT view (payment pending; TDS pending/NA by the
    batch total; GST awaiting/NA by the partner's registration) - a real
    projected state, never a fabricated figure.

    `trail` is the prefetched compliance trail; callers with many rows pass it
    from _trail_map so the index stays ONE query. None means 'fetch it for
    this entry' (the single-row record_* return path)."""
    if trail is None:
        trail = compliance_trail(entry)
    blocked = _replaced_reason(entry, trail)
    partner = batch.partner
    if entry is not None:
        pay_status = entry.payment_status
        tds_status = entry.tds_deposit_status
        gst_status = entry.gst_deposit_status
        amount_paid = entry.amount_paid
    else:
        pay_status = models.LedgerPaymentStatus.PENDING
        tds_status = _default_tds_status(batch)
        gst_status = _default_gst_status(partner)
        amount_paid = None
    return {
        'batch_id': batch.id,
        'partner_id': partner.id,
        'partner': partner.name,
        'run_no': batch.run_no,
        'net_payable': _money(batch.total_net_payable),
        # ADJ-1 build note 4: of which released adjustment lines (INSIDE
        # the net above - footed with the policy rows; never added again).
        'adjustments': _money(batch.total_adjustments),
        # GAP-S5a R2: what was netted for cancelled policies and what is
        # actually paid - record_payment settles against amount_payable.
        'recovered': _money(batch.total_recovered),
        'amount_payable': _money(batch.amount_payable),
        'tds': _money(batch.total_tds),
        'payment_status': pay_status,
        'payment_status_label': models.LedgerPaymentStatus(pay_status).label,
        'amount_paid': _money(amount_paid),
        # LEDGER-UX-1: what is still to be paid - the figure the NEXT transfer
        # is recorded against (the whole amount payable until a part payment
        # lands, the rest after one, 0.00 once paid in full). Computed here so
        # the record modal never does money arithmetic in the browser.
        'balance_payable': (None if blocked is not None else
                            _money(_balance(batch, pay_status, amount_paid))),
        # How many transfers the recorded total is made of (since the last
        # reset): with more than one, the date and reference on this row are
        # the LATEST transfer's, and each one is in the trail.
        'payment_transfers': trail['transfers'],
        # Why no further payment may be recorded (a pre-2026-09-15
        # replacement - see _replaced_reason), or None.
        'payment_blocked_reason': blocked,
        'paid_on': (str(entry.paid_on) if (entry and entry.paid_on) else None),
        'payment_reference': entry.payment_reference if entry else '',
        'tds_status': tds_status,
        'tds_status_label': models.TdsDepositStatus(tds_status).label,
        'tds_deposited_on': (str(entry.tds_deposited_on)
                             if (entry and entry.tds_deposited_on) else None),
        'tds_challan_ref': entry.tds_challan_ref if entry else '',
        'gst_registered': partner.gst_registered,
        'gst_status': gst_status,
        'gst_status_label': models.GstDepositStatus(gst_status).label,
        'gst_period': entry.gst_period if entry else '',
        'notes': entry.notes if entry else '',
        'has_entry': entry is not None,
        # PAY-1: this row's net is a SNAPSHOT. When the sheet has moved
        # underneath it, say so here - the figure on this row is the one a
        # payment gets validated against, once, and never again.
        'drift_reason': drift,
        'history': trail['events'],
    }


def index(cycle):
    """The /ledger screen payload for `cycle` (a first-of-month date): the KPI
    row (paid / pending / partial counts + TDS-due + GST-awaiting + money
    totals), one row per PayoutBatch settling in the cycle, and the list-filter
    counts. Every money total is summed in PYTHON (GAP-S1d); nothing recomputes
    commission."""
    batches = list(models.PayoutBatch.objects.filter(month=cycle)
                   .select_related('partner')
                   .order_by('partner__name', 'run_no', 'id'))
    entries = {e.batch_id: e for e in
               models.PaymentLedgerEntry.objects.filter(batch__month=cycle)}
    # ONE query for the whole cycle's compliance trails, then grouped per entry
    # (a per-row fetch would be an N+1 across the batch list).
    trails = _trail_map(list(entries.values()))

    def _row_trail(entry):
        return EMPTY_TRAIL if entry is None else trails[entry.pk]

    drift = _drift_map(cycle, batches)
    rows = [_batch_row(b, entries.get(b.id),
                       trail=_row_trail(entries.get(b.id)),
                       drift=drift.get(b.id))
            for b in batches]

    def _count(pred):
        return sum(1 for r in rows if pred(r))

    paid = models.LedgerPaymentStatus.PAID
    partial = models.LedgerPaymentStatus.PARTIAL
    pending = models.LedgerPaymentStatus.PENDING

    def _tds_still_due(batch):
        entry = entries.get(batch.id)
        if entry is not None:
            return entry.tds_deposit_status == models.TdsDepositStatus.PENDING
        return _default_tds_status(batch) == models.TdsDepositStatus.PENDING

    paid_total = _sum([e for e in entries.values()
                       if e.amount_paid is not None], 'amount_paid')
    tds_due_total = _sum([b for b in batches if _tds_still_due(b)], 'total_tds')

    kpis = {
        'batches_total': len(rows),
        'paid_count': _count(lambda r: r['payment_status'] == paid),
        'partial_count': _count(lambda r: r['payment_status'] == partial),
        'pending_count': _count(lambda r: r['payment_status'] == pending),
        'tds_pending_count': _count(
            lambda r: r['tds_status'] == models.TdsDepositStatus.PENDING),
        'gst_awaiting_count': _count(
            lambda r: r['gst_status'] == models.GstDepositStatus.AWAITING),
        'net_total': _money(_sum(batches, 'total_net_payable')),
        # ADJ-1 build note 4: of which released adjustment lines (inside
        # net_total). GAP-S5a R2: the cycle's recoveries netted, and what
        # is payable after them.
        'adjustments_total': _money(_sum(batches, 'total_adjustments')),
        'recovered_total': _money(_sum(batches, 'total_recovered')),
        'payable_total': _money(_sum(batches, 'total_net_payable')
                                - _sum(batches, 'total_recovered')),
        'paid_total': _money(paid_total),
        'tds_due_total': _money(tds_due_total),
        # PAY-1: how many of these rows are settling a superseded figure.
        'stale_count': _count(lambda r: r['drift_reason'] is not None),
    }
    counts = {
        FILTER_ALL: len(rows),
        FILTER_PAID: kpis['paid_count'],
        FILTER_PENDING: kpis['pending_count'],
        FILTER_PARTIAL: kpis['partial_count'],
    }
    return {
        'cycle': cycle.strftime('%Y-%m'),
        'cycle_label': _cycle_label(cycle),
        'kpis': kpis,
        'counts': counts,
        'rows': rows,
        'can_edit': None,   # filled per-request by the view (role-aware)
    }


def settle_label(batch):
    """How a refusal names the figure a payment settles: 'net payable' when
    nothing was netted from it; 'amount payable (net X less recoveries Z)'
    otherwise - so a message never quotes a figure the reader cannot
    rebuild from the row. The released adjustment lines (ADJ-1 build note
    4) are INSIDE the net, footed with the policy rows, so they never
    appear as a separate part here; the row's `adjustments` says how much
    of the net they are."""
    recovered = batch.total_recovered or ZERO
    if recovered <= ZERO:
        return 'net payable'
    return ('amount payable (net %s less recoveries %s)'
            % (batch.total_net_payable, recovered))


def _lock_batch(batch):
    """LEDGER-UX-1: every ledger write takes the PAYOUT BATCH's row lock
    first. The batch always exists, so two writes to one payout queue here -
    including the very first recording, when there is no entry row yet to
    lock - and the second reads what the first committed. Without it a
    concurrent TDS or GST write could save a stale copy of the payment
    columns over a payment recorded a moment earlier. (A no-op on sqlite.)"""
    list(models.PayoutBatch.objects.select_for_update()
         .filter(pk=batch.pk).values_list('pk', flat=True))


def _not_in_future(day, what):
    if day is not None and day > timezone.localdate():
        raise ValueError(
            'A %s cannot be dated in the future (%s) - it records something '
            'that already happened.' % (what, day))


def _top_up_total(entry, trail, status, amt, ref, paid_on, net, label):
    """LEDGER-UX-1: a further transfer on a part-paid payout. `amt` is THIS
    transfer; the result is the total recorded so far. Every refusal names
    the part payment already recorded, because it is the figure the reader
    has to subtract. LOUD before anything is written."""
    blocked = _replaced_reason(entry, trail)
    if blocked is not None:
        raise ValueError(blocked)
    already = entry.amount_paid
    if amt <= ZERO:
        raise ValueError('The amount paid must be positive.')
    total = already + amt
    if total > net:
        raise ValueError(
            'This transfer (%s) and the %s already recorded come to %s, more '
            'than the %s (%s).' % (amt, already, total, label, net))
    if status == models.LedgerPaymentStatus.PAID and total != net:
        raise ValueError(
            'A PAID transfer must settle the rest of the %s (%s): with %s '
            'already recorded, that is %s. Record a smaller transfer as '
            'PARTIAL.' % (label, net, already, net - already))
    if status == models.LedgerPaymentStatus.PARTIAL and total >= net:
        raise ValueError(
            'With %s already recorded, this transfer settles the %s (%s) in '
            'full - record it as PAID.' % (already, label, net))
    if ref_key(ref) in trail['ref_keys'] | {ref_key(entry.payment_reference)}:
        raise ValueError(
            'Reference %s is already recorded on this payout - one bank '
            'transfer is recorded once.' % ref)
    if entry.paid_on is not None and paid_on < entry.paid_on:
        raise ValueError(
            'This transfer is dated %s, before the transfer already recorded '
            'on %s. Record transfers in the order they were paid; if one was '
            'missed, reset the payment record and record them again in order.'
            % (paid_on, entry.paid_on))
    return total


_PAYMENT_FIELDS = ['payment_status', 'amount_paid', 'paid_on',
                   'payment_reference', 'notes', 'updated_at']


# ---------------------------------------------------------------------------
# Audited writes (each: fetch -> LOUD-validate at entry -> mutate -> audit ->
# return the refreshed row). A wrong / missing value is a LOUD raise BEFORE any
# write; the view maps KeyError -> 404, ValueError -> 400.
# ---------------------------------------------------------------------------
@transaction.atomic
def record_payment(batch_id, status, amount_paid, payment_reference,
                   paid_on=None, notes='', actor=None):
    """Record a payment made OUTSIDE the platform against a batch (PAID = the
    full net settled; PARTIAL = less than the net). LOUD when the batch has no
    computed net (DRAFT), the status is not PAID/PARTIAL, the reference is
    missing (recorded, never generated), or the amount is out of range. Audited.
    Returns the refreshed ledger row.

    LEDGER-UX-1: on a PART-PAID entry this records ANOTHER transfer - its
    amount is added to the total, never replacing what is recorded (audited
    as ledger_payment_added); a PAID entry takes no further recording."""
    batch = _batch(batch_id)
    _require_computed(batch)
    _lock_batch(batch)
    if status not in (models.LedgerPaymentStatus.PAID,
                      models.LedgerPaymentStatus.PARTIAL):
        raise ValueError(
            'A recorded payment must be PAID or PARTIAL (got %r).' % status)
    # LEDGER-UX-2 item 6: a batch recovered IN FULL settles at 0.00 - no
    # bank transfer exists, so there is no UTR to demand and no value date
    # to age. The record then SAYS so instead of making the operator invent
    # either: the reference reads NIL and the recording day stands.
    zero_settlement = (batch.amount_payable is not None
                       and batch.amount_payable == ZERO)
    ref = (payment_reference or '').strip()
    if not ref:
        if not zero_settlement:
            raise ValueError(
                'A payment reference (the UTR / NEFT number) is required - '
                'the platform records it, it never generates one.')
        ref = 'NIL - nothing transferred (settled by recovery)'
    # PAY-11 / AUD-P5-001: and the DATE, checked HERE so the caller gets a
    # sentence rather than an IntegrityError from the DB constraint that also
    # enforces it. A payment record with no date cannot be aged, and the
    # TDS-deposit and GST-return deadlines both count FROM that date. A zero
    # settlement has no transfer to date, so the recording day stands.
    if paid_on is None:
        if not zero_settlement:
            raise ValueError(
                'A payment date is required - the TDS deposit and GST return '
                'deadlines are both counted from the day the partner was '
                'paid, so a payment with no date cannot be aged or '
                'evidenced.')
        paid_on = timezone.localdate()
    _not_in_future(paid_on, 'payment')
    amt = _to_decimal(amount_paid)
    # GAP-S5a R2: the figure a payment settles is the AMOUNT PAYABLE - the
    # net (policy rows and released adjustment lines, footed together) less
    # the recoveries netted into the batch - never the net alone once a
    # recovery applied. The two are equal when none did, so every message
    # names which one it is quoting (settle_label).
    net = batch.amount_payable
    label = settle_label(batch)
    existing = models.PaymentLedgerEntry.objects.filter(batch=batch).first()
    if (existing is not None
            and existing.payment_status == models.LedgerPaymentStatus.PAID):
        raise ValueError(
            'This payout is already recorded as paid in full (%s on %s, '
            'latest reference %s). A recorded payment is never replaced here; '
            'a wrong one is reset, with the reason, and recorded again.'
            % (existing.amount_paid, existing.paid_on,
               existing.payment_reference))
    top_up = (existing is not None
              and existing.payment_status == models.LedgerPaymentStatus.PARTIAL
              and existing.amount_paid is not None)
    if top_up:
        total = _top_up_total(existing, compliance_trail(existing), status,
                              amt, ref, paid_on, net, label)
    else:
        if amt < ZERO or (amt == ZERO and net > ZERO):
            raise ValueError('The amount paid must be positive.')
        if amt > net:
            raise ValueError(
                'The amount paid (%s) exceeds the %s (%s).'
                % (amt, label, net))
        if status == models.LedgerPaymentStatus.PAID and amt != net:
            raise ValueError(
                'A PAID payment must settle the full %s (%s); record a '
                'part payment as PARTIAL.' % (label, net))
        if status == models.LedgerPaymentStatus.PARTIAL and amt >= net:
            raise ValueError(
                'A PARTIAL payment must be less than the %s (%s); a '
                'full settlement is PAID.' % (label, net))
        total = amt

    entry, created = _entry_for(batch)
    before = None if created else _snapshot(entry)
    entry.payment_status = status
    entry.amount_paid = total
    entry.paid_on = paid_on
    entry.payment_reference = ref
    if notes:
        # LEDGER-UX-2 item 4: the drawer promises an append-only history,
        # so a later recording may never overwrite an earlier note. The
        # field is 500 chars; overflow refuses LOUDLY, never truncates.
        combined = ('%s\n%s' % (entry.notes, notes)
                    if entry.notes else notes)
        if len(combined) > 500:
            raise ValueError(
                'Notes are capped at 500 characters in total and this '
                'recording would take them to %d - shorten the note.'
                % len(combined))
        entry.notes = combined
    entry.save(update_fields=_PAYMENT_FIELDS)
    _audit(actor, PAYMENT_ADDED if top_up else PAYMENT_RECORDED, entry,
           before, _snapshot(entry))
    # PAY-1: the row handed straight back after a write carries the same
    # staleness signal the index does - one path must not be quieter
    # about a superseded figure than the other.
    return _batch_row(batch, entry,
                      drift=_drift_map(batch.month, [batch]).get(batch.id))


@transaction.atomic
def reset_payment(batch_id, reason, actor=None):
    """LEDGER-UX-1: the audited way out of a WRONG payment record - a typo, a
    transfer recorded out of order, a bounced transfer, or a part payment
    replaced before 2026-09-15. The payment facts go back to PENDING with no
    amount, date or reference (the state the model documents for money not
    yet paid); the TDS and GST facts are untouched; the reason is REQUIRED and
    kept on the audit row, whose BEFORE values keep everything that was
    recorded. Then each transfer is recorded again. LOUD when there is no
    recorded payment to reset. Returns the refreshed row."""
    batch = _batch(batch_id)
    _lock_batch(batch)
    why = (reason or '').strip()
    if not why:
        raise ValueError(
            'A reason is required to reset a payment record - it is what the '
            'next reader of this payout sees.')
    if len(why) > 500:
        raise ValueError('The reason may be at most 500 characters.')
    entry = models.PaymentLedgerEntry.objects.filter(batch=batch).first()
    if (entry is None
            or entry.payment_status not in models.LEDGER_PAID_STATUSES):
        raise ValueError(
            'There is no recorded payment on this payout to reset.')
    before = dict(_snapshot(entry), reason=None)
    entry.payment_status = models.LedgerPaymentStatus.PENDING
    entry.amount_paid = None
    entry.paid_on = None
    entry.payment_reference = ''
    entry.save(update_fields=_PAYMENT_FIELDS)
    _audit(actor, PAYMENT_RESET, entry, before,
           dict(_snapshot(entry), reason=why))
    return _batch_row(batch, entry,
                      drift=_drift_map(batch.month, [batch]).get(batch.id))


@transaction.atomic
def record_tds_deposit(batch_id, deposited_on=None, challan_ref='', actor=None):
    """Record that the TDS we deducted on a batch was deposited to the
    government. LOUD when the batch carries no TDS (NA) or the challan reference
    is missing (evidence over a bare flag). Audited. Returns the refreshed row."""
    batch = _batch(batch_id)
    _require_computed(batch)
    _lock_batch(batch)
    entry, created = _entry_for(batch)
    if entry.tds_deposit_status == models.TdsDepositStatus.NA:
        raise ValueError('This batch carries no TDS to deposit.')
    ref = (challan_ref or '').strip()
    if not ref:
        raise ValueError(
            'A TDS challan reference is required - the deposit is recorded '
            'with its evidence, never a bare flag.')
    _not_in_future(deposited_on, 'TDS deposit')
    before = _snapshot(entry) if not created else None
    entry.tds_deposit_status = models.TdsDepositStatus.DEPOSITED
    entry.tds_deposited_on = deposited_on
    entry.tds_challan_ref = ref
    entry.save(update_fields=['tds_deposit_status', 'tds_deposited_on',
                              'tds_challan_ref', 'updated_at'])
    _audit(actor, TDS_RECORDED, entry, before, _snapshot(entry))
    # PAY-1: the row handed straight back after a write carries the same
    # staleness signal the index does - one path must not be quieter
    # about a superseded figure than the other.
    return _batch_row(batch, entry,
                      drift=_drift_map(batch.month, [batch]).get(batch.id))


@transaction.atomic
def record_gst_deposit(batch_id, gst_period='', actor=None):
    """Record that a GST-registered partner deposited their GST for a period.
    LOUD when the partner is non-GST (NA - there is nothing to deposit) or the
    period is missing. Audited. Returns the refreshed row."""
    batch = _batch(batch_id)
    _require_computed(batch)
    _lock_batch(batch)
    entry, created = _entry_for(batch)
    if entry.gst_deposit_status == models.GstDepositStatus.NA:
        raise ValueError(
            '%s is not GST-registered - there is no GST deposit to record.'
            % batch.partner.name)
    period = (gst_period or '').strip()
    if not period:
        raise ValueError('The GST return period is required (e.g. 2026-07).')
    before = _snapshot(entry) if not created else None
    entry.gst_deposit_status = models.GstDepositStatus.DEPOSITED
    entry.gst_period = period
    entry.save(update_fields=['gst_deposit_status', 'gst_period',
                              'updated_at'])
    _audit(actor, GST_RECORDED, entry, before, _snapshot(entry))
    # PAY-1: the row handed straight back after a write carries the same
    # staleness signal the index does - one path must not be quieter
    # about a superseded figure than the other.
    return _batch_row(batch, entry,
                      drift=_drift_map(batch.month, [batch]).get(batch.id))
