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

from django.utils import timezone

from core import models, payout_holds, payouts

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


# ---------------------------------------------------------------------------
# The E7 hold view of a cycle (SPRINT_PAYOUT_GUARDS slice 3)
# ---------------------------------------------------------------------------
# This module summed the raw stored net_payable while invoices.py applies the
# 50/50 renewal hold - so a held health renewal was stated at its FULL amount
# on the payable KPI while the actual payout was half. Every payable figure
# below now foots from the SAME per-record contribution invoices._totals uses.

def _cycle_view(cycle):
    """(annotated, plan, blocked, blocked_ids) for one cycle - the single place
    the hold plan is derived, so the KPIs, the charts and the trend series can
    never disagree about what is payable.

    `blocked` maps partner_id -> the LOUD reason its hold plan refused; those
    partners' records are excluded from every payable total (their payable
    figure is not derivable, and the full figure would overstate it) and are
    reported as ON HOLD instead - counted where a reader sees them, never
    quietly dropped."""
    annotated = _annotate(list(payouts.scope_for_cycle(cycle)))
    records = [r for r, _ds in annotated]
    payable = [r for r, ds in annotated
               if ds in PAYABLE_STATUSES and r.net_payable is not None]
    plan, blocked = payout_holds.plans_for_scope(cycle, records, payable)
    return (annotated, plan, blocked,
            payout_holds.blocked_record_ids(records, blocked))


def _contrib_sum(records, plan, key):
    """Sum one figure over `records` using the E7 per-record CONTRIBUTION - the
    paid-half figures for a 50/50-held record, the stored figures otherwise.
    payout_holds.contribution is the SAME function invoices._totals foots a
    real batch with, so one number means one thing everywhere. Python-summed
    per-row Decimals (never a DB Sum())."""
    total = ZERO
    for r in records:
        value = payout_holds.contribution(r, plan)[key]
        if value is not None:
            total += value
    return total


# F-9b (s107 follow-on 37): the aging bucket LABELS, in display order - ONE
# tuple. `_bucket` returns a member of it and every aging table (the
# dashboard's hold aging, the Pending Payout report) is built FROM it, so a
# new or renamed bucket reaches every surface or none. Before this the
# boundaries were single-sourced (_bucket) but the labels were re-typed as a
# second tuple in reports.py, and a new label from _bucket would have
# KeyError'd the report on the first hold that landed in it.
AGING_BUCKETS = ('0-30', '31-60', '61-90', '90+')


def _bucket(age_days):
    """Aging bucket label for a hold's age in days (design: 0-30 / 31-60 /
    61-90 / 90+). A hold first held in the current cycle (or, defensively, a
    negative age from a future-dated first-held) lands in 0-30. Always a
    member of AGING_BUCKETS."""
    if age_days <= 30:
        return AGING_BUCKETS[0]
    if age_days <= 60:
        return AGING_BUCKETS[1]
    if age_days <= 90:
        return AGING_BUCKETS[2]
    return AGING_BUCKETS[3]


# ---------------------------------------------------------------------------
# KPI core - raw Decimals/ints over one cycle's annotated records. Formatting +
# the prior-cycle trend deltas are layered on top so both cycles use one code
# path (the current cycle and the comparison cycle are computed identically).
# ---------------------------------------------------------------------------

def _kpi_core(annotated, plan=None, blocked_ids=frozenset()):
    """The cycle's raw KPI aggregates. PAYABLE totals sum over the reconciled /
    calculated set (non-withheld computed figures) at their E7 CONTRIBUTION, so
    Gross + GST - TDS = Net is exact AND equals what the payout actually pays;
    the on-hold rollup counts held + mismatch records and sums only the figures
    that actually exist (a calc-HOLD record has none - it is counted, never
    summed).

    Slice 3: a record whose partner's hold plan REFUSED is not payable at any
    figure, so it leaves `payable` (and `reconciled`) and joins `exceptions` -
    its full stored net is then reported as withheld ON HOLD money, which is
    exactly what it is until someone configures the percentage."""
    payable = [r for r, ds in annotated
               if ds in PAYABLE_STATUSES and r.net_payable is not None
               and r.id not in blocked_ids]
    reconciled = [r for r, ds in annotated
                  if ds == payouts.RECONCILED and r.id not in blocked_ids]
    exceptions = [r for r, ds in annotated
                  if ds in EXCEPTION_STATUSES
                  or (r.id in blocked_ids and ds in PAYABLE_STATUSES)]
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

    # E7: the withheld half, rolled up so the smaller payable figure explains
    # itself. Counted over the PAYABLE members only - a plan entry for a record
    # that dropped out of scope would describe money nobody is deciding about.
    held_ids = [r.id for r in payable if plan and r.id in plan]
    held_amount = sum((plan[i].held_gross for i in held_ids), ZERO)

    return {
        'net_payable': _contrib_sum(payable, plan, 'net'),
        'gross_referral': _contrib_sum(payable, plan, 'gross'),
        'gst': _contrib_sum(payable, plan, 'gst'),
        'tds': _contrib_sum(payable, plan, 'tds'),
        'payable_count': len(payable),
        'renewal_hold_count': len(held_ids),
        'renewal_hold_amount': held_amount if held_ids else None,
        'reconciled_count': len(reconciled),
        'reconciled_amount': _contrib_sum(reconciled, plan, 'net'),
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
        # E7 (slice 3): the withheld half behind the payable figure. Never
        # folded away - a smaller net must say why it is smaller.
        'renewal_hold': {
            'count': core['renewal_hold_count'],
            'held_amount': _money(core['renewal_hold_amount']),
        },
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

def _payout_by_partner(annotated, plan=None, blocked_ids=frozenset()):
    """Top partners by net payable over the payable set (design: top 5 bars).
    Slice 3: the bar is the E7 CONTRIBUTION, so it matches the KPI above it;
    a partner whose hold plan refused has no bar (its figure is not derivable
    - it is reported in the needs-attention feed instead)."""
    tallies = {}
    for r, ds in annotated:
        if (ds not in PAYABLE_STATUSES or r.net_payable is None
                or r.id in blocked_ids):
            continue
        entry = tallies.setdefault(r.policy.partner_id,
                                   [r.policy.partner.name, ZERO])
        net = payout_holds.contribution(r, plan)['net']
        entry[1] += net if net is not None else ZERO
    ranked = sorted(tallies.values(), key=lambda t: t[1], reverse=True)
    return [{'partner': name, 'amount': _money(amount)}
            for name, amount in ranked[:TOP_N_PARTNERS]]


def _share(value, total):
    return round(float(value / total) * 100, 1) if total else 0.0


def _commission_by_insurer(annotated, plan=None, blocked_ids=frozenset()):
    """Gross-referral share by insurer over the payable set (design: donut). Top
    N insurers + an aggregated 'Others' slice. Slice 3: gross is the E7
    CONTRIBUTION (the paid half for a held renewal), and a refused partner's
    rows are out - the donut totals to the same gross the KPI states."""
    tallies = {}
    total = ZERO
    for r, ds in annotated:
        if ds not in PAYABLE_STATUSES or r.id in blocked_ids:
            continue
        gross = payout_holds.contribution(r, plan)['gross'] or ZERO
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
    buckets = OrderedDict((b, [0, ZERO]) for b in AGING_BUCKETS)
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


def _needs_attention(annotated, blocked=None, blocked_ids=frozenset()):
    """Held / mismatched records (each with its real reason) + a summary of the
    records currently awaiting an approval step. The design's 'Needs attention'
    feed - assembled only from real state.

    Slice 3: a record whose partner's E7 hold plan REFUSED is listed here with
    the refusal sentence verbatim. That is the half of the fix that keeps the
    other half honest - the money left the payable total, so a reader has to be
    able to see WHERE it went and what to do about it. It reads as a HOLD
    because that is what it is: nothing is payable until the percentage is
    configured or the record is resolved."""
    blocked = blocked or {}
    items = []
    for r, ds in annotated:
        if ds in EXCEPTION_STATUSES:
            reason = _attention_reason(r)
        elif r.id in blocked_ids and ds in PAYABLE_STATUSES:
            ds = payouts.HOLD
            reason = blocked.get(r.policy.partner_id, '')
        else:
            continue
        items.append({
            'kind': ds,
            'policy_no': r.policy.policy_no,
            'partner': r.policy.partner.name,
            'status_label': payouts.DISPLAY_LABELS[ds],
            'reason': reason,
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
        # Slice 3: each point is derived exactly as the current cycle's KPI is
        # (same hold plan, same blocked exclusion), so the line's last point
        # always equals the hero figure above it.
        annotated, plan, _blocked, blocked_ids = _cycle_view(month)
        payable = [r for r, ds in annotated
                   if ds in PAYABLE_STATUSES and r.net_payable is not None
                   and r.id not in blocked_ids]
        series.append({'cycle': month.strftime('%Y-%m'),
                       'net_payable': _money(_contrib_sum(payable, plan,
                                                          'net'))})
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
    annotated, plan, blocked, blocked_ids = _cycle_view(cycle)
    core = _kpi_core(annotated, plan, blocked_ids)

    prior = _prev_cycle(cycle)
    p_annotated, p_plan, _p_blocked, p_blocked_ids = _cycle_view(prior)
    prior_core = (_kpi_core(p_annotated, p_plan, p_blocked_ids)
                  if p_annotated else None)

    kpis = _format_kpis(core)
    # GAP-S5a R1 / D-61: the 'Recovery tracking' tile the proposal promised
    # (section 9). Its own rollup off core.recoveries for the cycle the
    # recoveries NET in - never folded into the payable figures above, which
    # stay what the engine computed. Function-local import: recoveries
    # imports ingestion + ledger; keeping the edge here cannot invert the
    # layering (reports imports this module).
    from core import recoveries
    kpis['recovery'] = recoveries.dashboard_rollup(cycle)

    # LATE-RELEASE-1: the policies released after their partner's payout
    # closed - payable, approved or not, and paid by NOTHING until the
    # partner's next payout is generated. Their own rollup (never folded
    # into the payable figures above, which stay the cycle's business) and
    # the FIRST rows of the needs-attention feed: money owed that no batch
    # carries is the loudest thing on this screen. Function-local import -
    # payout_carry imports this module.
    from core import payout_carry
    waiting = payout_carry.waiting_rows(cycle)
    nets = [net for _r, net, _why in waiting if net is not None]
    kpis['waiting_payout'] = {
        'count': len(waiting),
        'amount': _money(sum(nets, ZERO)) if waiting else None,
    }
    attention = _needs_attention(annotated, blocked, blocked_ids)
    late = [{
        'kind': payouts.display_status(r),
        'policy_no': r.policy.policy_no,
        'partner': r.policy.partner.name,
        'status_label': payouts.DISPLAY_LABELS[payouts.display_status(r)],
        'reason': why,
    } for r, _net, why in waiting]
    attention['total'] += len(late)
    attention['items'] = (late + attention['items'])[:NEEDS_ATTENTION_LIMIT]

    return {
        'cycle': cycle.strftime('%Y-%m'),
        'prior_cycle': prior.strftime('%Y-%m'),
        'has_data': bool(annotated),
        'kpis': kpis,
        'trends': _trends(core, prior_core),
        'net_payable_series': _net_payable_series(cycle),
        'payout_by_partner': _payout_by_partner(annotated, plan, blocked_ids),
        'commission_by_insurer': _commission_by_insurer(annotated, plan,
                                                        blocked_ids),
        'hold_aging': _hold_aging(cycle),
        'needs_attention': attention,
    }


# ---------------------------------------------------------------------------
# OPEN-ON-MONTH-1: the month the app opens on
# ---------------------------------------------------------------------------

def data_cycles(today=None):
    """The payout cycles that hold a book, and the one the app opens on.

    A cycle holds a book when at least one Policy was ingested for it - the
    same key the Master Payout and reconciliation scope on. `months` lists
    them all, newest first, so each stays reachable. `latest` is the newest
    one not after this month, or None when there is none.

    Why only consolidated books count (AUD-E2E-008's reason for the old
    pin): the app must not open on an EMPTY month. A book still mid-ingest
    has no policies yet, so it moves nothing. A future month (a mis-keyed
    upload) is listed but never becomes the month everyone opens on."""
    this_month = (today or timezone.localdate()).replace(day=1)
    found = (models.Policy.objects
             .exclude(ingestion_batch__isnull=True)
             .order_by()
             .values_list('ingestion_batch__cycle_month', flat=True)
             .distinct())
    months = sorted({m.replace(day=1) for m in found}, reverse=True)
    latest = next((m for m in months if m <= this_month), None)
    return {
        'latest': latest.strftime('%Y-%m') if latest else None,
        'months': [m.strftime('%Y-%m') for m in months],
    }
