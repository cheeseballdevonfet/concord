"""Dashboard read projection (S6 UI / spec UI_STRUCTURE screen 2 - the cycle
month-at-a-glance).

READ-ONLY AGGREGATION over the engine's already-computed CommissionRecords plus
their reconciliation + approval state. This module only COUNTS and SUMS; it
computes NO money and never recomputes a blessed figure - engine.py is
deliberately NOT imported here (seam (a) untouched). It reuses core.payouts for
the COMPOSITE display status + cycle scope (SINGLE SOURCE - no status enum is
redeclared here).

NO SILENT WRONG PAYOUT, applied to aggregates: a HELD / unresolved record (motor
OD/TP, no-rate) carries NULL money and is NEVER folded into a payable total. It
rolls up only as an on-hold COUNT (its withheld figure, if it even has one,
surfaced separately), so every KPI is traceable to the rows behind it and no
fabricated rupee is ever summed.

Totals sum over the PAYABLE set only (composite status reconciled | calculated -
the non-withheld computed figures), so the hero derivation
Gross + GST - TDS = Net stays exact. Withheld figures (a mismatch / not-found on a
computed record) and held records (no computable figure) live in their own
on-hold rollup, never in the payable totals.

Trends are computed against the PRIOR calendar month and returned as null when no
prior-cycle data exists (never a fabricated delta). The net-payable series spans
only the cycles that actually have records - a single-cycle install honestly
yields a single point.
"""
from collections import OrderedDict
from datetime import date
from decimal import Decimal

from core import models, payouts

# Composite display statuses whose records carry a real, non-withheld payable.
# Held / mismatch / pending are EXCLUDED here on purpose (their money is
# withheld) - they are reported in the on-hold / pending rollups instead.
PAYABLE_STATUSES = (payouts.RECONCILED, payouts.CALCULATED)
# The "needs resolution" discrepancy set - a calc HOLD or a recon MISMATCH.
# DR-1: PENDING (awaiting-insurer) is DELIBERATELY NOT here - it is a softer
# state, tracked + aged in its own rollup, never counted as a discrepancy.
EXCEPTION_STATUSES = (payouts.HOLD, payouts.MISMATCH)

ZERO = Decimal('0')
TOP_N_PARTNERS = 5
TOP_N_INSURERS = 4          # + one aggregated "Others" slice
NEEDS_ATTENTION_LIMIT = 6
TREND_WINDOW = 6            # cycles shown in the net-payable trend series

# The KPI keys the prior-cycle trend delta is computed for.
TREND_KEYS = ('net_payable', 'gross_referral', 'gst', 'tds',
              'reconciled_amount', 'on_hold_count', 'on_hold_amount',
              'pending_count', 'partners_cleared')


def _money(value):
    """Exact-decimal string (or null) - never a lossy float, never a coerced 0
    (matches every other money field on the payout surfaces)."""
    return None if value is None else str(value)


def _prev_cycle(cycle):
    """The first-of-month before `cycle`."""
    if cycle.month == 1:
        return date(cycle.year - 1, 12, 1)
    return date(cycle.year, cycle.month - 1, 1)


def _annotate(records):
    """Pair each scoped record with its COMPOSITE display status, computed once
    (reuses the prefetched reconciliations - no extra query per row)."""
    return [(r, payouts.display_status(r)) for r in records]


def _bucket(age_days):
    """Aging bucket label for a hold's age in days (design: 0-30 / 31-60 /
    61-90 / 90+). A hold first held in the current cycle (or, defensively, a
    negative age from a future-dated first-held) lands in 0-30."""
    if age_days <= 30:
        return '0-30'
    if age_days <= 60:
        return '31-60'
    if age_days <= 90:
        return '61-90'
    return '90+'


# ---------------------------------------------------------------------------
# KPI core - raw Decimals/ints over one cycle's annotated records. Formatting +
# the prior-cycle trend deltas are layered on top so both cycles use one code
# path (the current cycle and the comparison cycle are computed identically).
# ---------------------------------------------------------------------------

def _kpi_core(annotated):
    """The cycle's raw KPI aggregates. PAYABLE totals sum over the reconciled /
    calculated set (non-withheld computed figures) so Gross + GST - TDS = Net is
    exact; the on-hold rollup counts held + mismatch records and sums only the
    figures that actually exist (a calc-HOLD record has none - it is counted,
    never summed)."""
    payable = [r for r, ds in annotated
               if ds in PAYABLE_STATUSES and r.net_payable is not None]
    reconciled = [r for r, ds in annotated if ds == payouts.RECONCILED]
    exceptions = [r for r, ds in annotated if ds in EXCEPTION_STATUSES]
    mismatch = [r for r, ds in annotated if ds == payouts.MISMATCH]
    # DR-1: awaiting-insurer holds - a payable withheld only because no insurer
    # MIS row has arrived. It carries a computed net_payable (it was CALCULATED
    # before the recon hold), so the withheld figure is summable + surfaced.
    pending = [r for r, ds in annotated if ds == payouts.PENDING]

    def _sum(records, attr):
        return sum((getattr(r, attr) for r in records
                    if getattr(r, attr) is not None), ZERO)

    # A partner is "cleared" when it has records this cycle and EVERY one is
    # reconciled (ready to release). Any hold / mismatch / not-yet-reconciled
    # record leaves the partner uncleared - never optimistically counted.
    by_partner = {}
    for r, ds in annotated:
        by_partner.setdefault(r.policy.partner_id, []).append(ds)
    partners_cleared = sum(
        1 for statuses in by_partner.values()
        if statuses and all(s == payouts.RECONCILED for s in statuses))

    return {
        'net_payable': _sum(payable, 'net_payable'),
        'gross_referral': _sum(payable, 'gross_referral'),
        'gst': _sum(payable, 'gst_amount'),
        'tds': _sum(payable, 'tds_amount'),
        'payable_count': len(payable),
        'reconciled_count': len(reconciled),
        'reconciled_amount': _sum(reconciled, 'net_payable'),
        'on_hold_count': len(exceptions),
        # Only the withheld-but-COMPUTED figures (a mismatch / not-found on a
        # calculated record). A calc-HOLD record (net_payable is None) adds to
        # the count, never to this amount (NO SILENT WRONG PAYOUT).
        'on_hold_amount': _sum(exceptions, 'net_payable'),
        'on_hold_no_figure_count': sum(1 for r in exceptions
                                       if r.net_payable is None),
        'mismatch_count': len(mismatch),
        # DR-1 pending (awaiting-insurer) rollup - its own bucket, never in the
        # on-hold discrepancy count.
        'pending_count': len(pending),
        'pending_amount': _sum(pending, 'net_payable'),
        'partners_total': len(by_partner),
        'partners_cleared': partners_cleared,
    }


def _format_kpis(core):
    """The KPI payload the tiles render - money as exact-decimal strings, counts
    as ints."""
    return {
        'net_payable': _money(core['net_payable']),
        'gross_referral': _money(core['gross_referral']),
        'gst': _money(core['gst']),
        'tds': _money(core['tds']),
        'payable_count': core['payable_count'],
        'reconciled': {
            'count': core['reconciled_count'],
            'amount': _money(core['reconciled_amount']),
        },
        'on_hold': {
            'count': core['on_hold_count'],
            'amount': _money(core['on_hold_amount']),
            'no_figure_count': core['on_hold_no_figure_count'],
            'mismatch_count': core['mismatch_count'],
        },
        'pending': {
            'count': core['pending_count'],
            'amount': _money(core['pending_amount']),
        },
        'partners': {
            'total': core['partners_total'],
            'cleared': core['partners_cleared'],
        },
    }


def _delta_pct(current, prior):
    """Percentage change current-vs-prior, rounded to 1dp; None when prior is
    absent or zero (a delta against nothing would be fabricated)."""
    if prior is None:
        return None
    prior = Decimal(prior)
    if prior == ZERO:
        return None
    return round(float((Decimal(current) - prior) / prior) * 100, 1)


def _trends(core, prior_core):
    """The prior-cycle trend deltas (percent, or null). All null when the prior
    cycle has no data - the UI then shows no delta chip (honest 'first cycle')."""
    if prior_core is None:
        return {k: None for k in TREND_KEYS}
    return {k: _delta_pct(core[k], prior_core[k]) for k in TREND_KEYS}


# ---------------------------------------------------------------------------
# Charts + lists
# ---------------------------------------------------------------------------

def _payout_by_partner(annotated):
    """Top partners by net payable over the payable set (design: top 5 bars)."""
    tallies = {}
    for r, ds in annotated:
        if ds not in PAYABLE_STATUSES or r.net_payable is None:
            continue
        entry = tallies.setdefault(r.policy.partner_id,
                                   [r.policy.partner.name, ZERO])
        entry[1] += r.net_payable
    ranked = sorted(tallies.values(), key=lambda t: t[1], reverse=True)
    return [{'partner': name, 'amount': _money(amount)}
            for name, amount in ranked[:TOP_N_PARTNERS]]


def _share(value, total):
    return round(float(value / total) * 100, 1) if total else 0.0


def _commission_by_insurer(annotated):
    """Gross-referral share by insurer over the payable set (design: donut). Top
    N insurers + an aggregated 'Others' slice."""
    tallies = {}
    total = ZERO
    for r, ds in annotated:
        if ds not in PAYABLE_STATUSES:
            continue
        gross = r.gross_referral or ZERO
        tallies[r.policy.insurer] = tallies.get(r.policy.insurer, ZERO) + gross
        total += gross
    ranked = sorted(tallies.items(), key=lambda kv: kv[1], reverse=True)
    slices = [{'insurer': name, 'amount': _money(amt),
               'share': _share(amt, total)}
              for name, amt in ranked[:TOP_N_INSURERS]]
    rest = ranked[TOP_N_INSURERS:]
    if rest:
        rest_sum = sum((amt for _, amt in rest), ZERO)
        slices.append({'insurer': 'Others', 'amount': _money(rest_sum),
                       'share': _share(rest_sum, total)})
    return {'total_gross': _money(total), 'slices': slices}


def _hold_aging(cycle):
    """The GLOBAL pending-payout hold queue (every OPEN payout hold, mirrors
    recon.open_hold_item_ids - it is inherently cross-cycle carry-forward) aged
    by first_held_cycle relative to `cycle`, bucketed 0-30 / 31-60 / 61-90 / 90+.
    Amount sums the withheld payable (the record's net_payable) where it exists;
    a not-found hold with no computable figure adds to the count only.

    A REJECTED record is excluded even if it still carries a stale OPEN recon
    item (an approval kill does not supersede a prior hold): a killed record is
    never a payable, so it is never a PENDING payout - excluding it keeps this
    chart consistent with the cycle-scoped KPIs + the trend series (both drop
    REJECTED) and never inflates the aging with a figure that will not be paid."""
    buckets = OrderedDict((b, [0, ZERO]) for b in
                          ('0-30', '31-60', '61-90', '90+'))
    items = (models.ReconciliationItem.objects
             .filter(payout_hold=True, hold_state=models.HoldState.OPEN)
             .exclude(commission_record__status=models.CommissionStatus.REJECTED)
             .select_related('commission_record'))
    for it in items:
        held_from = it.first_held_cycle or it.cycle_month
        age_days = (cycle - held_from).days if held_from else 0
        cell = buckets[_bucket(age_days)]
        cell[0] += 1
        amount = it.commission_record.net_payable
        if amount is not None:
            cell[1] += amount
    return [{'bucket': label, 'count': count, 'amount': _money(amount)}
            for label, (count, amount) in buckets.items()]


def _attention_reason(record):
    """Why a record needs attention: the calc HOLD reason, else the latest
    reconciliation's hold reason - never invented. Rendered PLAIN-LANGUAGE
    (AUD-D1-004, payouts.humanize_hold_reason): this helper feeds the
    dashboard feed, the Pending Payout report cell and the Partner-MIS
    held-row payload - all display surfaces; the stored reason and the
    drawer's verbatim provenance view are untouched."""
    if record.status == models.CommissionStatus.HOLD:
        return payouts.humanize_hold_reason(record.hold_reason)
    item = payouts.latest_reconciliation(record)
    if item is not None and item.hold_reason:
        return payouts.humanize_hold_reason(item.hold_reason)
    return ''


def _needs_attention(annotated):
    """Held / mismatched records (each with its real reason) + a summary of the
    records currently awaiting an approval step. The design's 'Needs attention'
    feed - assembled only from real state."""
    items = []
    for r, ds in annotated:
        if ds not in EXCEPTION_STATUSES:
            continue
        items.append({
            'kind': ds,
            'policy_no': r.policy.policy_no,
            'partner': r.policy.partner.name,
            'status_label': payouts.DISPLAY_LABELS[ds],
            'reason': _attention_reason(r),
        })
    total = len(items)

    # Records in-flight in the approval chain, grouped by the step they await.
    steps = {}
    for r, ds in annotated:
        if r.current_step:
            steps[r.current_step] = steps.get(r.current_step, 0) + 1
    step_rows = [{'step': s, 'step_label': models.ApprovalStep(s).label,
                  'count': n}
                 for s, n in sorted(steps.items(), key=lambda kv: kv[0])]

    return {
        'total': total,
        'items': items[:NEEDS_ATTENTION_LIMIT],
        'approvals': {'count': sum(steps.values()), 'steps': step_rows},
    }


def _net_payable_series(cycle):
    """Net-payable per cycle for the trend line (design: last 6 cycles). Spans
    only the cycles that actually have non-rejected records, up to and including
    `cycle` - so a single-cycle install honestly yields a single point, never a
    fabricated 6-point curve."""
    months = sorted({
        d for d in models.CommissionRecord.objects
        .filter(policy__ingestion_batch__cycle_month__lte=cycle)
        .exclude(status=models.CommissionStatus.REJECTED)
        .values_list('policy__ingestion_batch__cycle_month', flat=True)
        .distinct()
        if d is not None
    })[-TREND_WINDOW:]

    series = []
    for month in months:
        annotated = _annotate(payouts.scope_for_cycle(month))
        net = sum((r.net_payable for r, ds in annotated
                   if ds in PAYABLE_STATUSES and r.net_payable is not None),
                  ZERO)
        series.append({'cycle': month.strftime('%Y-%m'),
                       'net_payable': _money(net)})
    return series


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_dashboard(cycle):
    """The full month-at-a-glance payload for `cycle` (a first-of-month date):
    KPIs (+ prior-cycle trends), the net-payable trend series, payout-by-partner
    and commission-by-insurer charts, the hold-aging queue, and the
    needs-attention feed. Every figure traces to the rows behind it; a held /
    unresolved figure is never folded into a payable total."""
    records = list(payouts.scope_for_cycle(cycle))
    annotated = _annotate(records)
    core = _kpi_core(annotated)

    prior = _prev_cycle(cycle)
    prior_records = list(payouts.scope_for_cycle(prior))
    prior_core = _kpi_core(_annotate(prior_records)) if prior_records else None

    return {
        'cycle': cycle.strftime('%Y-%m'),
        'prior_cycle': prior.strftime('%Y-%m'),
        'has_data': bool(records),
        'kpis': _format_kpis(core),
        'trends': _trends(core, prior_core),
        'net_payable_series': _net_payable_series(cycle),
        'payout_by_partner': _payout_by_partner(annotated),
        'commission_by_insurer': _commission_by_insurer(annotated),
        'hold_aging': _hold_aging(cycle),
        'needs_attention': _needs_attention(annotated),
    }
