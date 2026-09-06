"""GAP-S5a R1 (D-61): a policy that has been CANCELLED is never paid.

THE RULE (Pooja 2026-08-26, D-46: "Recovery happens the next month for every
cancellation"; 2026-08-25, D-35: a partner with no business for two months is
recovered from directly). A cancellation is a FACT about the policy, recorded
by a human (core.recoveries.record_cancellation - nothing in any file the
client has sent carries a cancellation signal, measured 2026-09-06: every
lead_status is 'Policy Issue' / 'Service Completed' / 'Payment Done'). Its
money consequence depends on what the platform had done with the record when
the fact arrived:

  - NOT YET PAID (CALCULATED / HOLD, no non-DRAFT payout batch): the record
    must leave the payable set NOW and stay out. That is this module - a
    run-site HOLD in the multi_year_guard / pa_guard shape, applied the
    moment the cancellation is recorded AND re-asserted by calc_runs on
    every run, so a later recompute can never quietly price it back in.
  - ALREADY PAID (a member of a GENERATED / STAGED / SENT / PAID batch): the
    record is left exactly as it was - the money went out and the figures
    are the evidence - and a core.models.Recovery carries what comes back,
    netted against the partner's next payout (R2) or recovered directly.

WHAT THIS MODULE IS. A read-only predicate over a computed record plus the
ONE place a cancellation hold is applied (`apply_hold`), so calc_runs and
recoveries can never word or null it two different ways. It recomputes
nothing, imports no engine, decides no rate. Money is nulled to the engine's
own HOLD shape; `applied_rules` is KEPT so the cell that produced the figure
is still named for whoever triages.

WHAT IT NEVER TOUCHES. An APPROVED / REJECTED record, or one already in a
payout batch: the hold is for money that has not left; money that has left
is the Recovery's business, and an approver's decision is the chain's.
"""
from core import models

HOLD_PREFIX = 'POLICY CANCELLED (D-46, GAP-S5a). '

# The record states a cancellation hold may act on: the money has not left
# and no approver has signed it. Everything else is left alone by design.
_HOLDABLE = (models.CommissionStatus.CALCULATED, models.CommissionStatus.HOLD)


def cancellation_for(policy):
    """The PolicyCancellation on `policy`, or None. One query, no guessing:
    the reverse OneToOne is the only source."""
    try:
        return policy.cancellation
    except models.PolicyCancellation.DoesNotExist:
        return None


def flag_for(record):
    """None when the record is not a finding, else {'cancellation', 'note'}.

    A FINDING is a record that (a) could still be paid (CALCULATED, or HOLD
    for some other reason - a HOLD is re-worded so the cancellation is the
    stated reason, never hidden behind an older one), (b) belongs to a
    cancelled policy, and (c) is not in a payout batch. A record in a batch
    is money that left: the Recovery, not a hold, answers for it."""
    if record.status not in _HOLDABLE:
        return None
    if record.payout_batch_id is not None:
        return None
    cancellation = cancellation_for(record.policy)
    if cancellation is None:
        return None
    if record.status == models.CommissionStatus.HOLD and (
            record.hold_reason or '').startswith(HOLD_PREFIX):
        return None
    return {
        'cancellation': cancellation,
        # Authored HERE so the hold reason, the recovery row and any chip
        # word the same fact once.
        'note': ('This policy was cancelled on %s (source: %s%s). Nothing is '
                 'paid on a cancelled policy; the record is held out of every '
                 'payout. It was never paid, so there is nothing to recover.'
                 % (cancellation.cancelled_on.isoformat(),
                    cancellation.get_source_display(),
                    (', ref %s' % cancellation.reference)
                    if cancellation.reference else '')),
    }


def apply_hold(record, note):
    """Route the record to HOLD with the cancellation as its stated reason,
    money nulled to the engine's HOLD shape, applied_rules kept. The ONE
    implementation calc_runs and recoveries both call."""
    record.status = models.CommissionStatus.HOLD
    record.hold_reason = (HOLD_PREFIX + note)[:500]
    record.rate_used = None
    record.gross_referral = None
    record.gst_amount = None
    record.final_referral = None
    record.tds_pct = None
    record.tds_amount = None
    record.net_payable = None
    record.save(update_fields=[
        'status', 'hold_reason', 'rate_used', 'gross_referral', 'gst_amount',
        'final_referral', 'tds_pct', 'tds_amount', 'net_payable',
        'updated_at'])
    return record
