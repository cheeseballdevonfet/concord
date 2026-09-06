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
  - APPLIED (R2), RECOVERED_DIRECT (Finance records a reference - the D-35
    path), WRITTEN_OFF (Finance, reason required).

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

from core import cancellation_guard, ingestion, ledger, models

# Who may RECORD a cancellation: the closure write tier - the person holding
# the statement or the sheet (one spelling of that tier, imported).
RECOVERY_RECORD_ROLES = ingestion.CLOSURE_ROLES
# Who may SETTLE a recovery outside a payout or write it off: the ledger's
# Finance tier - it is a payment fact, the same sensitivity as 'mark paid'.
RECOVERY_SETTLE_ROLES = ledger.LEDGER_EDIT_ROLES

RECOVERY_AUDIT_ACTIONS = ('CANCELLATION_RECORDED',
                          'RECOVERY_SETTLED_DIRECT',
                          'RECOVERY_WRITTEN_OFF')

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


def row(recovery):
    c = recovery.cancellation
    policy = c.policy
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
        'cycles_carried': recovery.cycles_carried,
        'applied_batch_id': recovery.applied_batch_id,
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
        # Money left: copy what was paid, exactly as stored - never
        # re-priced. R2 nets it; the figures here are the claim.
        recovery = models.Recovery.objects.create(
            cancellation=cancellation, partner=policy.partner,
            recovery_cycle=recovery_cycle_for(cancelled_on),
            status=models.RecoveryStatus.OPEN,
            gross_referral=record.gross_referral,
            gst_amount=record.gst_amount,
            tds_amount=record.tds_amount,
            net_payable=record.net_payable)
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
# Reads: the index, the report body, the dashboard rollup
# ---------------------------------------------------------------------------

# A recovery that still represents money owed to BeyondSure. WRITTEN_OFF and
# NOTHING_PAID represent no money; APPLIED / RECOVERED_DIRECT represent money
# that came back.
_OWED = (models.RecoveryStatus.OPEN,)
_CAME_BACK = (models.RecoveryStatus.APPLIED,
              models.RecoveryStatus.RECOVERED_DIRECT)


def _scope(cycle, filters=None):
    """Recoveries whose recovery_cycle is `cycle` - the cycle they net in -
    under the report filters. Ordered for a stable table."""
    filters = filters or {}
    qs = (models.Recovery.objects
          .filter(recovery_cycle=cycle)
          .select_related('cancellation__policy', 'cancellation__recorded_by',
                          'partner', 'settled_by'))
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


def totals(recoveries):
    """Python sums (never a DB Sum()) over the three money states."""
    owed = [r for r in recoveries if r.status in _OWED]
    back = [r for r in recoveries if r.status in _CAME_BACK]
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
    }


def index(cycle, filters=None):
    recoveries = _scope(cycle, filters)
    return {
        'cycle': cycle.strftime('%Y-%m'),
        'recoveries': [row(r) for r in recoveries],
        'totals': totals(recoveries),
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
        {'key': 'status', 'label': 'Recovery', 'kind': 'text', 'align': 'left'},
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
        rows.append({
            'id': r.pk,
            'status': r.status,
            'record_id': c.commission_record_id,
            'cells': {
                'policy_no': c.policy.policy_no,
                'partner': r.partner.name,
                'insurer': c.policy.insurer,
                'product': c.policy.product,
                'cancelled_on': c.cancelled_on.isoformat(),
                'source': c.get_source_display(),
                'status': r.get_status_display(),
                'paid_net': _money(r.net_payable),
                'insurer_recovered': _money(c.insurer_recovered_amount),
                'reference': c.reference or (c.note[:60] if c.note else ''),
            },
        })
    t = totals(recoveries)
    return {
        'columns': columns,
        'rows': rows,
        'totals': {
            'paid_net': t['open_net'] if t['open_count'] else (
                t['recovered_net'] if t['recovered_count'] else None),
            'insurer_recovered': t['insurer_recovered'],
        },
        'aging': None,
        'note': (
            'One row per cancellation recovered in this cycle (D-46: the '
            'month after the cancellation). "Net paid" is what the platform '
            'paid on that policy, copied as stored, never re-priced; a dash '
            'means the record had not been paid, so it is held instead and '
            'nothing is recovered. "Insurer took back" is stated from the '
            'statement when known, never derived. Netting an open recovery '
            'against the partner\'s next payout is a separate, gated step '
            '(GAP-S5a R2); until it lands an open recovery is a claim on '
            'record, not a deduction made.'),
        'blocked': None,
        'summary': t,
    }


def dashboard_rollup(cycle):
    """The 'Recovery tracking' tile the proposal promised: for the cycle
    they net in - how many cancellations, how much is owed and open, how
    much came back, and how many were caught before payment."""
    return totals(_scope(cycle))
