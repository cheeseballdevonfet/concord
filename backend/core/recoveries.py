"""GAP-S5a R1 (D-61): cancellations and what comes back - the data home the
Recovery Amount Report and the recovery dashboard tile never had.

WHAT THE CLIENT HAS SAID (all of it, verbatim in DECISIONS):
  - D-46 (2026-08-26): "Recovery happens the next month for every
    cancellation."  -> the recovery CYCLE is the month after the
    cancellation.
  - D-35 (2026-08-25): "Recovery is done in the next cycle. If a partner has
    no business for 2 consecutive months, it will be recovered by a partner
    directly with the mutual discussion."  -> a recovery that cannot be
    netted is settled OUTSIDE a payout, by Finance, with a reference.
  - the AMOUNT was read back to her as "the full referral paid on that
    policy comes back" and answered "go by the grid rule" / the D-46 line -
    never contradicted, never stated in her own words. So the amount is the
    ONLY non-inventing reading: what the platform PAID, copied from the
    record, never re-priced, never pro-rated.
  - what STARTS a recovery (an insurer statement? the closure sheet?) was
    never answered, and no file she has sent carries a cancellation signal
    (measured 2026-09-06). So R1's trigger is an explicit, audited human act
    with the SOURCE stated - never a guess from a column.

TWO OBJECTS, BECAUSE THEY ARE TWO THINGS. `PolicyCancellation` is the fact:
one per policy, who told us, when, reference, immutable. `Recovery` is the
money consequence with a lifecycle - and every cancellation gets exactly one,
so the report has one row per cancellation whatever happened to the money:
  - NOTHING_PAID: the record had not left the platform. It is HELD out of
    every payout (cancellation_guard) and there is nothing to recover.
  - OPEN: the record was in a non-DRAFT payout batch. The paid figures are
    copied onto the Recovery; it nets against the partner's next payout (R2
    - the netting into invoices.generate_batch is a separate, gated slice
    because it changes what a partner is paid).
  - APPLIED (R2: netted into a generated payout batch - applied_batch
    names it), RECOVERED_DIRECT (Finance records a reference - the D-35
    path), WRITTEN_OFF (Finance, reason required).

R2 (2026-09-06, the netting; D-61 amended). invoices.generate_batch calls
apply_to_batch AFTER it has footed the members' net: the partner's OPEN
recoveries whose recovery_cycle is on or before the batch month are taken
OLDEST FIRST, and each one is applied WHOLE if it fits in what is left of
the net - a recovery is never split across batches (which figures of a
gross / GST / TDS / net set would go where is a rule nobody has stated)
and a batch never recovers more than its members are worth. The batch
stores total_recovered; amount_payable = net - recovered is what the
ledger settles and the advice prints under "Less: recoveries". A
re-generate UN-applies this batch's recoveries first and re-selects. What
does not fit, or finds no payable business, stays OPEN and CARRIES:
cycles_carried is the number of cycles it has waited past its own, and at
DIRECT_RECOVERY_AFTER_CYCLES (2 - D-35's "no business for 2 consecutive
months") it is flagged DUE FOR DIRECT RECOVERY on the report and the
dashboard, for Finance to settle by hand. The paid figures are what the
batch PAID: for a record whose batch withheld half (E7), the paid-half
figures re-derived by payout_holds.paid_split_for, never the full ones.

TWO LEGS ON THE REPORT (the BRD's own words: "Amounts recovered by insurers
for cancelled policies"): the PARTNER leg is what we paid and now recover -
computed; the INSURER leg is what the insurer took back from BeyondSure -
STATED by the operator when known (from the statement), never derived, a
dash otherwise.

SEAMS. (a) untouched: no rate, no formula, no recomputation; the paid
figures are copied, not computed. (b) untouched: nothing is sent. (c) a
cancellation is a write on real money's provenance - the roles are the
closure write tier (the person holding the statement or sheet) to RECORD
and the Finance tier to SETTLE, both imported, both audited.
"""
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core import cancellation_guard, ingestion, ledger, models, payout_holds

# Who may RECORD a cancellation: the closure write tier - the person holding
# the statement or the sheet (one spelling of that tier, imported).
RECOVERY_RECORD_ROLES = ingestion.CLOSURE_ROLES
# Who may SETTLE a recovery outside a payout or write it off: the ledger's
# Finance tier - it is a payment fact, the same sensitivity as 'mark paid'.
RECOVERY_SETTLE_ROLES = ledger.LEDGER_EDIT_ROLES

RECOVERY_AUDIT_ACTIONS = ('CANCELLATION_RECORDED',
                          'RECOVERY_SETTLED_DIRECT',
                          'RECOVERY_WRITTEN_OFF',
                          # R2: written by invoices.generate_batch only.
                          'RECOVERY_APPLIED',
                          'RECOVERY_UNAPPLIED')

# D-35 (Pooja, 2026-08-25): "If a partner has no business for 2 consecutive
# months, it will be recovered by a partner directly with the mutual
# discussion." An OPEN recovery that has carried this many cycles past its
# own is DUE FOR DIRECT RECOVERY - flagged, never auto-settled.
DIRECT_RECOVERY_AFTER_CYCLES = 2

ZERO = Decimal('0')
_NOTE_MAX = 500
_REF_MAX = 200


def can_record(user):
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in RECOVERY_RECORD_ROLES)


def can_settle(user):
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in RECOVERY_SETTLE_ROLES)


# ---------------------------------------------------------------------------
# The two rules
# ---------------------------------------------------------------------------

def recovery_cycle_for(cancelled_on):
    """D-46: the first day of the month AFTER the cancellation. December
    rolls to January of the next year; nothing is ever recovered in the
    cancellation's own month."""
    if cancelled_on.month == 12:
        return date(cancelled_on.year + 1, 1, 1)
    return date(cancelled_on.year, cancelled_on.month + 1, 1)


def is_paid(record):
    """Money LEFT: the record is a member of a payout batch that is past
    DRAFT. A DRAFT batch has NULL totals and no document; nothing about it
    reached a partner."""
    if record is None or record.payout_batch_id is None:
        return False
    return record.payout_batch.status != models.PayoutBatchStatus.DRAFT


def paid_figures_for(record):
    """R2: the four figures the platform PAID on `record` - the paid-half
    figures when the record's own batch withheld half of it (E7), else the
    stored figures. This is the amount a recovery claims; it is what the
    partner received, never what the engine computed in full. Raises
    (LOUD, -> 400 at recording) when the paid half cannot be restated."""
    split = payout_holds.paid_split_for(record)
    if split is not None:
        return {'gross': split.paid_gross, 'gst': split.paid_gst,
                'tds': split.paid_tds, 'net': split.paid_net}
    return {'gross': record.gross_referral, 'gst': record.gst_amount,
            'tds': record.tds_amount, 'net': record.net_payable}


def months_between(earlier, later):
    """Whole cycles from first-of-month `earlier` to first-of-month `later`
    (0 when the same month or `later` is earlier - a recovery is never
    carried a negative number of cycles)."""
    return max(0, (later.year - earlier.year) * 12
               + (later.month - earlier.month))


def cycles_carried_at(recovery, as_of):
    """How many cycles `recovery` has waited past its own, as of the cycle
    `as_of`: the stored figure for a recovery that is no longer OPEN (frozen
    at the moment it was applied), the live count for an OPEN one."""
    if recovery.status != models.RecoveryStatus.OPEN or as_of is None:
        return recovery.cycles_carried
    return months_between(recovery.recovery_cycle, as_of)


def is_direct_due(recovery, as_of):
    """D-35 as a READ: an OPEN recovery carried DIRECT_RECOVERY_AFTER_CYCLES
    or more cycles is due for direct recovery. Nothing is settled here."""
    return (recovery.status == models.RecoveryStatus.OPEN
            and cycles_carried_at(recovery, as_of)
            >= DIRECT_RECOVERY_AFTER_CYCLES)


# ---------------------------------------------------------------------------
# Input validation (LOUD ValueError -> 400; never a silent default)
# ---------------------------------------------------------------------------

def _clean_text(value, label, max_len, required=False):
    text = (value or '').strip() if isinstance(value, str) else (
        '' if value is None else str(value).strip())
    if required and not text:
        raise ValueError('%s is required.' % label)
    if len(text) > max_len:
        raise ValueError('%s is longer than %d characters.' % (label, max_len))
    return text


def _clean_date(value, label):
    if isinstance(value, date):
        return value
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError('%s is required.' % label)
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        raise ValueError('%s must be a date (YYYY-MM-DD).' % label)


def _clean_optional_amount(value, label):
    """None stays None (the insurer leg is STATED when known, never
    derived); anything else goes through the ledger's own money parser -
    NaN / Infinity / sub-paise refused - and must not be negative."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    amount = ledger._to_decimal(value)
    if amount < ZERO:
        raise ValueError('%s cannot be negative - it is the amount the '
                         'insurer took back, stated as a positive figure.'
                         % label)
    return amount


def _clean_source(value):
    source = (value or '').strip()
    if source not in models.CancellationSource.values:
        raise ValueError('source must be one of %s.'
                         % ', '.join(models.CancellationSource.values))
    return source


# ---------------------------------------------------------------------------
# Serialisation (money as exact-decimal strings, never floats)
# ---------------------------------------------------------------------------

def _money(value):
    return None if value is None else str(value)


def _user(user):
    if user is None:
        return None
    return user.get_full_name() or user.username


def row(recovery, as_of=None):
    """One recovery as the screens / API see it. `as_of` (a first-of-month
    date) makes cycles_carried and direct_due live for an OPEN row; without
    it the stored counter is shown (the act return paths)."""
    c = recovery.cancellation
    policy = c.policy
    applied = recovery.applied_batch if recovery.applied_batch_id else None
    return {
        'id': recovery.pk,
        'cancellation_id': c.pk,
        'policy_id': policy.pk,
        'policy_no': policy.policy_no,
        'partner': recovery.partner.name,
        'partner_id': recovery.partner_id,
        'insurer': policy.insurer,
        'product': policy.product,
        'cancelled_on': c.cancelled_on.isoformat(),
        'source': c.source,
        'source_label': c.get_source_display(),
        'reference': c.reference,
        'note': c.note,
        'recorded_by': _user(c.recorded_by),
        'recorded_at': c.recorded_at.isoformat() if c.recorded_at else None,
        'record_status_at_recording': c.record_status_at_recording,
        'paid_at_recording': c.paid_at_recording,
        'insurer_recovered_amount': _money(c.insurer_recovered_amount),
        'recovery_cycle': recovery.recovery_cycle.isoformat(),
        'status': recovery.status,
        'status_label': recovery.get_status_display(),
        'gross_referral': _money(recovery.gross_referral),
        'gst_amount': _money(recovery.gst_amount),
        'tds_amount': _money(recovery.tds_amount),
        'net_payable': _money(recovery.net_payable),
        'cycles_carried': cycles_carried_at(recovery, as_of),
        # D-35 as a read: flagged, never auto-settled.
        'direct_due': is_direct_due(recovery, as_of),
        'applied_batch_id': recovery.applied_batch_id,
        'applied_batch_month': (applied.month.isoformat()
                                if applied is not None else None),
        'settled_on': (recovery.settled_on.isoformat()
                       if recovery.settled_on else None),
        'settled_reference': recovery.settled_reference,
        'settled_by': _user(recovery.settled_by),
        'settled_note': recovery.settled_note,
    }


# ---------------------------------------------------------------------------
# The acts
# ---------------------------------------------------------------------------

def _audit(actor, action, entity_type, pk, before, after):
    models.AuditLog.objects.create(
        actor=actor, action=action, entity_type=entity_type,
        entity_id=str(pk), before_values=before, after_values=after)


@transaction.atomic
def record_cancellation(policy_id, cancelled_on, source, reference='',
                        note='', insurer_recovered_amount=None, actor=None):
    """Record that a policy was cancelled and open its Recovery. One
    cancellation per policy (a second is refused, never merged). Refuses a
    future date, an unknown source, and a record with neither a reference
    nor a note - a cancellation with no trace of where it came from is not a
    fact anyone can check. Returns the recovery row."""
    policy = (models.Policy.objects
              .select_related('partner')
              .filter(pk=policy_id).first())
    if policy is None:
        raise KeyError(policy_id)
    if cancellation_guard.cancellation_for(policy) is not None:
        raise ValueError(
            'Policy %s already carries a cancellation (recorded %s). A '
            'cancellation is recorded once; correct it through Finance, '
            'never by recording a second one.'
            % (policy.policy_no,
               policy.cancellation.cancelled_on.isoformat()))
    cancelled_on = _clean_date(cancelled_on, 'cancelled_on')
    if cancelled_on > timezone.localdate():
        raise ValueError('cancelled_on cannot be in the future.')
    source = _clean_source(source)
    reference = _clean_text(reference, 'reference', _REF_MAX)
    note = _clean_text(note, 'note', _NOTE_MAX)
    if not reference and not note:
        raise ValueError('A reference or a note is required - where did the '
                         'cancellation come from?')
    insurer_amount = _clean_optional_amount(insurer_recovered_amount,
                                            'insurer_recovered_amount')

    record = getattr(policy, 'commission_record', None)
    paid = is_paid(record)
    cancellation = models.PolicyCancellation.objects.create(
        policy=policy, commission_record=record, cancelled_on=cancelled_on,
        source=source, reference=reference, note=note,
        recorded_by=actor,
        record_status_at_recording=(record.status if record else ''),
        paid_at_recording=paid,
        insurer_recovered_amount=insurer_amount)

    if paid:
        # Money left: copy what was PAID - the paid-half figures when the
        # batch withheld half (E7), the stored figures otherwise - never
        # re-priced. R2 nets it; the figures here are the claim.
        figures = paid_figures_for(record)
        recovery = models.Recovery.objects.create(
            cancellation=cancellation, partner=policy.partner,
            recovery_cycle=recovery_cycle_for(cancelled_on),
            status=models.RecoveryStatus.OPEN,
            gross_referral=figures['gross'],
            gst_amount=figures['gst'],
            tds_amount=figures['tds'],
            net_payable=figures['net'])
        outcome = 'OPEN: paid figures copied, nets in %s' % (
            recovery.recovery_cycle.isoformat())
    else:
        recovery = models.Recovery.objects.create(
            cancellation=cancellation, partner=policy.partner,
            recovery_cycle=recovery_cycle_for(cancelled_on),
            status=models.RecoveryStatus.NOTHING_PAID)
        outcome = 'NOTHING_PAID'
        # Take the record out of the payable set NOW - not at the next run.
        # EXCEPT a record inside the approval chain: calc_runs never touches
        # one (a HOLD from outside the chain would strand current_step on a
        # non-CALCULATED record), and neither does this. The approvals belt
        # (approvals.RUN_SITE_GUARDS) refuses its APPROVE naming the
        # cancellation; SEND BACK withdraws it to the run, which holds it.
        if record is not None:
            flag = cancellation_guard.flag_for(record)
            if flag is not None and record.current_step:
                outcome += ('; record %s is in the approval chain at %s - '
                            'approval will be refused, send back to hold'
                            % (record.pk, record.current_step))
            elif flag is not None:
                cancellation_guard.apply_hold(record, flag['note'])
                outcome += '; record %s held' % record.pk

    _audit(actor, 'CANCELLATION_RECORDED', 'PolicyCancellation',
           cancellation.pk, None,
           {'policy_id': policy.pk, 'policy_no': policy.policy_no,
            'partner_id': policy.partner_id,
            'cancelled_on': cancelled_on.isoformat(), 'source': source,
            'reference': reference, 'note': note,
            'record_id': record.pk if record else None,
            'record_status_at_recording': cancellation.record_status_at_recording,
            'paid_at_recording': paid,
            'insurer_recovered_amount': _money(insurer_amount),
            'recovery_id': recovery.pk, 'recovery_status': recovery.status,
            'recovery_cycle': recovery.recovery_cycle.isoformat(),
            'net_payable': _money(recovery.net_payable),
            'outcome': outcome})
    return row(recovery)


def _open_recovery(recovery_id):
    recovery = (models.Recovery.objects
                .select_related('cancellation__policy', 'partner')
                .filter(pk=recovery_id).first())
    if recovery is None:
        raise KeyError(recovery_id)
    if recovery.status != models.RecoveryStatus.OPEN:
        raise ValueError(
            'Recovery %s is %s, not OPEN - only an open recovery can be '
            'settled or written off.' % (recovery_id,
                                         recovery.get_status_display()))
    return recovery


@transaction.atomic
def settle_direct(recovery_id, settled_on, reference, note='', actor=None):
    """D-35: the partner paid it back OUTSIDE a payout. Finance records the
    fact with a reference and a date; the platform moves no money."""
    recovery = _open_recovery(recovery_id)
    settled_on = _clean_date(settled_on, 'settled_on')
    if settled_on > timezone.localdate():
        raise ValueError('settled_on cannot be in the future.')
    reference = _clean_text(reference, 'reference', _REF_MAX, required=True)
    note = _clean_text(note, 'note', _NOTE_MAX)
    before = {'status': recovery.status}
    recovery.status = models.RecoveryStatus.RECOVERED_DIRECT
    recovery.settled_on = settled_on
    recovery.settled_reference = reference
    recovery.settled_note = note
    recovery.settled_by = actor
    recovery.save(update_fields=['status', 'settled_on', 'settled_reference',
                                 'settled_note', 'settled_by', 'updated_at'])
    _audit(actor, 'RECOVERY_SETTLED_DIRECT', 'Recovery', recovery.pk, before,
           {'status': recovery.status, 'settled_on': settled_on.isoformat(),
            'reference': reference, 'note': note,
            'net_payable': _money(recovery.net_payable)})
    return row(recovery)


@transaction.atomic
def write_off(recovery_id, note, actor=None):
    """Finance decides not to recover it. The reason is the whole record."""
    recovery = _open_recovery(recovery_id)
    note = _clean_text(note, 'note', _NOTE_MAX, required=True)
    before = {'status': recovery.status}
    recovery.status = models.RecoveryStatus.WRITTEN_OFF
    recovery.settled_on = timezone.localdate()
    recovery.settled_note = note
    recovery.settled_by = actor
    recovery.save(update_fields=['status', 'settled_on', 'settled_note',
                                 'settled_by', 'updated_at'])
    _audit(actor, 'RECOVERY_WRITTEN_OFF', 'Recovery', recovery.pk, before,
           {'status': recovery.status, 'note': note,
            'net_payable': _money(recovery.net_payable)})
    return row(recovery)


# ---------------------------------------------------------------------------
# R2: netting into a payout batch (called by invoices.generate_batch ONLY)
# ---------------------------------------------------------------------------

def _open_for(partner_id, cycle):
    """The partner's OPEN recoveries due on or before `cycle`, oldest
    first - the order they are applied in."""
    return (models.Recovery.objects
            .filter(partner_id=partner_id,
                    status=models.RecoveryStatus.OPEN,
                    recovery_cycle__lte=cycle)
            .select_related('cancellation__policy')
            .order_by('recovery_cycle', 'id'))


def select_for(partner_id, cycle, net, open_rows=None):
    """PURE: which OPEN recoveries WOULD apply against a net of `net` for
    this partner-cycle, oldest first, each taken WHOLE only if it fits in
    what is left. The same selection generate_batch persists, so the live
    projection, the documents and the stored batch cannot disagree.
    `open_rows` is the optional prefetched list (open_by_partner)."""
    if net is None or net <= ZERO:
        return []
    rows = open_rows if open_rows is not None else list(_open_for(partner_id,
                                                                  cycle))
    room = net
    chosen = []
    for r in rows:
        if r.net_payable is not None and ZERO < r.net_payable <= room:
            chosen.append(r)
            room -= r.net_payable
    return chosen


def open_by_partner(cycle):
    """{partner_id: [OPEN recoveries due on or before cycle, oldest first]}
    in ONE query - for the index / ledger drift paths, which must not grow
    a query per batch."""
    out = {}
    for r in (models.Recovery.objects
              .filter(status=models.RecoveryStatus.OPEN,
                      recovery_cycle__lte=cycle)
              .select_related('cancellation__policy')
              .order_by('recovery_cycle', 'id')):
        out.setdefault(r.partner_id, []).append(r)
    return out


def applied_on(batch):
    """The recoveries a generated batch netted (the persisted fact)."""
    if batch is None:
        return []
    return list(models.Recovery.objects
                .filter(applied_batch=batch,
                        status=models.RecoveryStatus.APPLIED)
                .select_related('cancellation__policy')
                .order_by('recovery_cycle', 'id'))


def recovered_total(recoveries_):
    return _sum(recoveries_, 'net_payable')


def unapply_from_batch(batch, actor=None):
    """Re-open everything `batch` had applied (a re-generate re-selects from
    the OPEN set as it stands now). Audited per row. Returns the count."""
    n = 0
    for r in applied_on(batch):
        before = {'status': r.status, 'applied_batch_id': r.applied_batch_id,
                  'cycles_carried': r.cycles_carried}
        r.status = models.RecoveryStatus.OPEN
        r.applied_batch = None
        r.cycles_carried = 0
        r.save(update_fields=['status', 'applied_batch', 'cycles_carried',
                              'updated_at'])
        _audit(actor, 'RECOVERY_UNAPPLIED', 'Recovery', r.pk, before,
               {'status': r.status, 'batch_id': batch.pk,
                'net_payable': _money(r.net_payable),
                'reason': 'payout batch re-generated'})
        n += 1
    return n


def apply_to_batch(batch, net, actor=None):
    """Net the partner's OPEN recoveries into `batch` (already footed at the
    members' net `net`): oldest first, whole ones that fit. Marks each
    APPLIED with applied_batch and its cycles_carried frozen at this
    moment; audited per row. Returns the applied list - the caller sums
    them into batch.total_recovered. Must run inside generate_batch's
    transaction, AFTER unapply_from_batch."""
    applied = []
    for r in select_for(batch.partner_id, batch.month, net):
        before = {'status': r.status}
        r.status = models.RecoveryStatus.APPLIED
        r.applied_batch = batch
        r.cycles_carried = months_between(r.recovery_cycle, batch.month)
        r.save(update_fields=['status', 'applied_batch', 'cycles_carried',
                              'updated_at'])
        _audit(actor, 'RECOVERY_APPLIED', 'Recovery', r.pk, before,
               {'status': r.status, 'batch_id': batch.pk,
                'batch_month': batch.month.isoformat(),
                'policy_no': r.cancellation.policy.policy_no,
                'recovery_cycle': r.recovery_cycle.isoformat(),
                'cycles_carried': r.cycles_carried,
                'gross_referral': _money(r.gross_referral),
                'gst_amount': _money(r.gst_amount),
                'tds_amount': _money(r.tds_amount),
                'net_payable': _money(r.net_payable)})
        applied.append(r)
    return applied


def unapplied_that_fit(batch, live_net, open_rows=None):
    """PAY-1 drift, R2 leg: OPEN recoveries of the batch's partner that
    would fit in the room the batch has NOT used (live net less what it
    already recovered) - a batch footed before a cancellation was recorded
    is stale in exactly the way a moved member is."""
    if batch is None or live_net is None:
        return []
    room = live_net - (batch.total_recovered or ZERO)
    return select_for(batch.partner_id, batch.month, room, open_rows)


# ---------------------------------------------------------------------------
# Reads: the index, the report body, the dashboard rollup
# ---------------------------------------------------------------------------

# A recovery that still represents money owed to BeyondSure. WRITTEN_OFF and
# NOTHING_PAID represent no money; APPLIED / RECOVERED_DIRECT represent money
# that came back.
_OWED = (models.RecoveryStatus.OPEN,)
_CAME_BACK = (models.RecoveryStatus.APPLIED,
              models.RecoveryStatus.RECOVERED_DIRECT)


def _scope(cycle, filters=None):
    """Recoveries LIVE in `cycle`: those whose recovery_cycle is `cycle`
    (the cycle they net in, whatever happened to them), plus the OPEN ones
    from earlier cycles that CARRIED into it (R2 - still owed here, and the
    D-35 flag is read off them). Under the report filters. Ordered for a
    stable table."""
    from django.db.models import Q
    filters = filters or {}
    qs = (models.Recovery.objects
          .filter(Q(recovery_cycle=cycle)
                  | (Q(status=models.RecoveryStatus.OPEN)
                     & Q(recovery_cycle__lt=cycle)))
          .select_related('cancellation__policy', 'cancellation__recorded_by',
                          'partner', 'settled_by', 'applied_batch'))
    if filters.get('partner'):
        qs = qs.filter(partner_id=filters['partner'])
    if filters.get('insurer'):
        qs = qs.filter(cancellation__policy__insurer=filters['insurer'])
    if filters.get('product'):
        qs = qs.filter(cancellation__policy__product=filters['product'])
    return list(qs.order_by('partner__name', 'cancellation__policy__policy_no'))


def _sum(recoveries, attr):
    return sum((getattr(r, attr) for r in recoveries
                if getattr(r, attr) is not None), ZERO)


def totals(recoveries, as_of=None):
    """Python sums (never a DB Sum()) over the three money states, plus the
    R2 carry rollup (as_of = the cycle being read)."""
    owed = [r for r in recoveries if r.status in _OWED]
    back = [r for r in recoveries if r.status in _CAME_BACK]
    applied = [r for r in recoveries
               if r.status == models.RecoveryStatus.APPLIED]
    carried = [r for r in owed if cycles_carried_at(r, as_of) > 0]
    due = [r for r in owed if is_direct_due(r, as_of)]
    insurer = [r.cancellation for r in recoveries
               if r.cancellation.insurer_recovered_amount is not None]
    return {
        'count': len(recoveries),
        'nothing_paid_count': sum(1 for r in recoveries
                                  if r.status == models.RecoveryStatus.NOTHING_PAID),
        'open_count': len(owed),
        'open_net': _money(_sum(owed, 'net_payable')) if owed else None,
        'recovered_count': len(back),
        'recovered_net': _money(_sum(back, 'net_payable')) if back else None,
        'written_off_count': sum(1 for r in recoveries
                                 if r.status == models.RecoveryStatus.WRITTEN_OFF),
        'insurer_recovered': (
            _money(sum((c.insurer_recovered_amount for c in insurer), ZERO))
            if insurer else None),
        'insurer_stated_count': len(insurer),
        # R2: netted into payout batches / carried / D-35 due for direct.
        'applied_count': len(applied),
        'applied_net': _money(_sum(applied, 'net_payable')) if applied else None,
        'carried_count': len(carried),
        'direct_due_count': len(due),
        'direct_due_net': _money(_sum(due, 'net_payable')) if due else None,
    }


def index(cycle, filters=None):
    recoveries = _scope(cycle, filters)
    return {
        'cycle': cycle.strftime('%Y-%m'),
        'recoveries': [row(r, as_of=cycle) for r in recoveries],
        'totals': totals(recoveries, as_of=cycle),
        'direct_recovery_after_cycles': DIRECT_RECOVERY_AFTER_CYCLES,
        'statuses': [{'value': v, 'label': label}
                     for v, label in models.RecoveryStatus.choices],
        'sources': [{'value': v, 'label': label}
                    for v, label in models.CancellationSource.choices],
    }


def report_body(cycle, filters=None):
    """The Recovery Amount report's table in core.reports' self-describing
    shape. One row per cancellation whose recovery nets in `cycle`; the
    partner leg is computed (copied from what was paid), the insurer leg is
    stated or a dash. Not BLOCKED any more - `blocked` is None."""
    recoveries = _scope(cycle, filters)
    columns = [
        {'key': 'policy_no', 'label': 'Policy', 'kind': 'text', 'align': 'left'},
        {'key': 'partner', 'label': 'Partner', 'kind': 'text', 'align': 'left'},
        {'key': 'insurer', 'label': 'Insurer', 'kind': 'text', 'align': 'left'},
        {'key': 'product', 'label': 'Product', 'kind': 'text', 'align': 'left'},
        {'key': 'cancelled_on', 'label': 'Cancelled on', 'kind': 'date',
         'align': 'left'},
        {'key': 'source', 'label': 'Source', 'kind': 'text', 'align': 'left'},
        # REC-1: a STATUS column - the screen renders the RecoveryStatus chip
        # (row.status) with THIS cell's text as its label (the xlsx export
        # writes the same text), so the D-35 flag and the applied-batch
        # month read the same on the table and in the file.
        {'key': 'status', 'label': 'Recovery', 'kind': 'status',
         'align': 'left'},
        {'key': 'carried', 'label': 'Carried (cycles)', 'kind': 'int',
         'align': 'right'},
        {'key': 'paid_net', 'label': 'Net paid (to recover)', 'kind': 'money',
         'align': 'right'},
        {'key': 'insurer_recovered', 'label': 'Insurer took back',
         'kind': 'money', 'align': 'right'},
        {'key': 'reference', 'label': 'Reference', 'kind': 'text',
         'align': 'left'},
    ]
    rows = []
    for r in recoveries:
        c = r.cancellation
        status_text = r.get_status_display()
        if is_direct_due(r, cycle):
            status_text = ('DUE FOR DIRECT RECOVERY - carried %d cycles '
                           '(D-35)' % cycles_carried_at(r, cycle))
        elif (r.status == models.RecoveryStatus.APPLIED
              and r.applied_batch_id):
            status_text = 'Applied in the %s payout' % (
                r.applied_batch.month.strftime('%b %Y'))
        rows.append({
            'id': r.pk,
            'status': r.status,
            'record_id': c.commission_record_id,
            # REC-1: the ONE loud state on this table (D-35 due for direct
            # recovery) - the screen paints the chip red; text carries it too.
            'loud': is_direct_due(r, cycle),
            'cells': {
                'policy_no': c.policy.policy_no,
                'partner': r.partner.name,
                'insurer': c.policy.insurer,
                'product': c.policy.product,
                'cancelled_on': c.cancelled_on.isoformat(),
                'source': c.get_source_display(),
                'status': status_text,
                'carried': cycles_carried_at(r, cycle),
                'paid_net': _money(r.net_payable),
                'insurer_recovered': _money(c.insurer_recovered_amount),
                'reference': c.reference or (c.note[:60] if c.note else ''),
            },
        })
    t = totals(recoveries, as_of=cycle)
    return {
        'columns': columns,
        'rows': rows,
        'totals': {
            'carried': None,
            'paid_net': t['open_net'] if t['open_count'] else (
                t['recovered_net'] if t['recovered_count'] else None),
            'insurer_recovered': t['insurer_recovered'],
        },
        'aging': None,
        'note': (
            'One row per cancellation live in this cycle: due to net here '
            '(D-46: the month after the cancellation) or still open from an '
            'earlier cycle and carried in. "Net paid" is what the platform '
            'PAID on that policy (the paid half when the payout withheld '
            'half), never re-priced; a dash means the record had not been '
            'paid, so it is held instead and nothing is recovered. An open '
            'recovery nets into the partner\'s next generated payout, oldest '
            'first, whole only if it fits; one carried %d cycles is DUE FOR '
            'DIRECT RECOVERY (D-35) and is settled by Finance by hand. '
            '"Insurer took back" is stated from the statement when known, '
            'never derived.' % DIRECT_RECOVERY_AFTER_CYCLES),
        'blocked': None,
        'summary': t,
    }


def dashboard_rollup(cycle):
    """The 'Recovery tracking' tile the proposal promised: for the cycle
    they are live in - how many cancellations, how much is owed and open,
    how much came back (applied in a payout or recovered directly), how
    many were caught before payment, and how many are due for direct
    recovery (D-35)."""
    return totals(_scope(cycle), as_of=cycle)
