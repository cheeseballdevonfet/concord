"""M7 Reports & MIS read service (spec UI_STRUCTURE screen 9).

The six BRD reports, plus the W-1 Zero-Payout Sweep (a money-safety report
rather than a BRD one - see core.zero_sweep for why it earns a place beside
them), as READ-ONLY projections over the engine's already-computed
CommissionRecords + their reconciliation + ingestion state. This module only
GROUPS, COUNTS and SUMS; it computes NO money and never recomputes a blessed
figure - engine.py is deliberately NOT imported here (seam (a) untouched). It
reuses core.payouts (the composite display status + cycle scope + reconciliation
projection) and core.dashboard (the hold-aging buckets), never redeclaring a
status enum or a bucket boundary (FULL-CHAIN PROPAGATION).

NO SILENT WRONG PAYOUT, applied to every report: a held / unresolved figure
carries NULL money and is surfaced as a dash + its reason - never folded into a
payable total, never coerced to a number. Report TOTALS sum the per-row Decimals
in PYTHON (GAP-S1d note / OQ-12b: sum-of-rounded-rows, foot-to-the-paise), NEVER
a database Sum() over the money columns.

The Recovery Amount report has no data home and no written rule (GAP-S5a): it
renders a scope-honest BLOCKED state, never a fabricated table.

Each report payload is a self-describing table:
  {columns: [{key,label,kind,align}], rows: [{id,status?,record_id?,cells:{}}],
   totals: {} | None, aging: [] | None, note: str | None, blocked: {} | None}
so the React screen renders every report from one generic table component.
"""
from collections import OrderedDict
from decimal import Decimal

from core import dashboard, models, payouts, zero_sweep

ZERO = Decimal('0')

# Column-kind vocabulary the frontend maps to alignment + formatting. Declared
# here (the data source) so the screen never guesses a cell's type.
TEXT, INT, MONEY, PERCENT, DATE, STATUS = (
    'text', 'int', 'money', 'percent', 'date', 'status')


def _money(value):
    """Exact-decimal string (or null) - never a lossy float, never a coerced 0
    (matches every money field on the payout surfaces)."""
    return None if value is None else str(value)


def _sum(records, attr):
    """Sum an attribute over records in PYTHON (per-row Decimals), skipping
    NULLs - the foot-to-the-paise totals rule (never a DB Sum())."""
    return sum((getattr(r, attr) for r in records
                if getattr(r, attr) is not None), ZERO)


# ---------------------------------------------------------------------------
# Report registry - the picker's segments. short_label is the abbreviated
# segment caption (fixed-width segments cannot hold the full name); title is the
# full report name restored beneath the picker.
# ---------------------------------------------------------------------------

PARTNER_PAYOUT = 'partner-payout'
INSURER_COMMISSION = 'insurer-commission'
PENDING_PAYOUT = 'pending-payout'
ERROR_REPORT = 'error-report'
GST_TDS = 'gst-tds'
ZERO_PAYOUT = 'zero-payout'
RECOVERY = 'recovery'

REPORT_META = [
    {'key': PARTNER_PAYOUT, 'short_label': 'Partner',
     'title': 'Partner Payout MIS',
     'description': 'Per-partner gross referral, GST, TDS and net payable '
                    '(net = gross + GST - TDS) over the cycle\'s payable '
                    'policies.'},
    {'key': INSURER_COMMISSION, 'short_label': 'Insurer',
     'title': 'Insurance Company Commission',
     'description': 'Referral paid out vs commission received from each '
                    'insurer, with the margin. A policy with no insurer MIS '
                    'yet stays a dash, never assumed.'},
    {'key': PENDING_PAYOUT, 'short_label': 'Pending',
     'title': 'Pending Payout',
     'description': 'Policies whose payout is pending - awaiting insurer '
                    'commission or flagged in reconciliation - aged into '
                    'buckets.'},
    {'key': ERROR_REPORT, 'short_label': 'Errors',
     'title': 'Error Report',
     'description': 'Reconciliation mismatches, commission losses (out >= in) '
                    'and duplicate policies, each surfaced with its reason.'},
    {'key': GST_TDS, 'short_label': 'GST/TDS',
     'title': 'GST & TDS',
     'description': 'Per-partner taxable base, GST (registered partners only) '
                    'and TDS at the partner\'s entity basis.'},
    {'key': ZERO_PAYOUT, 'short_label': 'Zero pay',
     'title': 'Zero-Payout Sweep',
     'description': 'Every policy carrying a premium that computed to a ZERO '
                    'payout. The one failure shape that pays nothing without '
                    'raising a hold - finance confirms each one before any '
                    'approval.'},
    {'key': RECOVERY, 'short_label': 'Recovery',
     'title': 'Recovery Amount',
     'description': 'Amounts to recover from partners (clawback / negative '
                    'commission).'},
]
REPORT_KEYS = [m['key'] for m in REPORT_META]
_META_BY_KEY = {m['key']: m for m in REPORT_META}


# ---------------------------------------------------------------------------
# Scope + filters + facets
# ---------------------------------------------------------------------------

def _matches(record, filters):
    """Whether a CommissionRecord passes the (optional) partner / insurer /
    product filters. Exact matches on the values the facets offer."""
    partner = (filters.get('partner') or '').strip()
    if partner and record.policy.partner.name != partner:
        return False
    insurer = (filters.get('insurer') or '').strip()
    if insurer and record.policy.insurer != insurer:
        return False
    product = (filters.get('product') or '').strip()
    if product and record.policy.product != product:
        return False
    return True


def filtered_scope(cycle, filters):
    """The cycle's Master Payout records (payouts.scope_for_cycle - the SINGLE
    source of what is on the sheet, REJECTED already excluded) narrowed by the
    active partner / insurer / product filters."""
    return [r for r in payouts.scope_for_cycle(cycle) if _matches(r, filters)]


def report_facets(cycle):
    """The filter-dropdown options over the WHOLE cycle scope (stable as
    filters narrow the rows - the same convention the payout / audit filters
    use). Products carry their display label; partners / insurers are the raw
    values the records store (what the backend stores, sorted)."""
    records = list(payouts.scope_for_cycle(cycle))
    partners = sorted({r.policy.partner.name for r in records})
    insurers = sorted({r.policy.insurer for r in records})
    products = sorted({r.policy.product for r in records})
    return {
        'partners': partners,
        'insurers': insurers,
        'products': [{'value': p, 'label': models.ProductLine(p).label}
                     for p in products],
    }


# ---------------------------------------------------------------------------
# Report 1 - Partner Payout MIS
# ---------------------------------------------------------------------------

def _partner_payout(records):
    """Per-partner payable totals (reconciled + calculated, non-withheld). Each
    column is summed in Python from the stored per-row Decimals. Under D-1
    round-at-END (s55) every stored figure is quantized INDEPENDENTLY, so
    gross + GST - TDS can differ from net by a paisa per row at the partner /
    grand-total level (net stays the authoritative per-row engine sum). The
    OUTBOUND documents surface that delta as an explicit rounding_adjustment
    line (invoices._rounding_adjustment); this INTERNAL report presents the
    raw sums - a presentation rule here would be a new finance decision."""
    payable = [r for r in records
               if payouts.display_status(r) in dashboard.PAYABLE_STATUSES
               and r.net_payable is not None]

    by_partner = OrderedDict()
    for r in sorted(payable, key=lambda x: x.policy.partner.name):
        by_partner.setdefault(r.policy.partner.name, []).append(r)

    rows = []
    for name, recs in by_partner.items():
        rows.append({
            'id': 'partner-%s' % name,
            'status': None,
            'record_id': None,
            'cells': {
                'partner': name,
                'policies': len(recs),
                'gross': _money(_sum(recs, 'gross_referral')),
                'gst': _money(_sum(recs, 'gst_amount')),
                'tds': _money(_sum(recs, 'tds_amount')),
                'net': _money(_sum(recs, 'net_payable')),
            },
        })

    totals = {
        'partner': 'All partners',
        'policies': len(payable),
        'gross': _money(_sum(payable, 'gross_referral')),
        'gst': _money(_sum(payable, 'gst_amount')),
        'tds': _money(_sum(payable, 'tds_amount')),
        'net': _money(_sum(payable, 'net_payable')),
    }
    return {
        'columns': [
            {'key': 'partner', 'label': 'Partner', 'kind': TEXT, 'align': 'left'},
            {'key': 'policies', 'label': 'Policies', 'kind': INT, 'align': 'right'},
            {'key': 'gross', 'label': 'Gross referral', 'kind': MONEY, 'align': 'right'},
            {'key': 'gst', 'label': 'GST', 'kind': MONEY, 'align': 'right'},
            {'key': 'tds', 'label': 'TDS', 'kind': MONEY, 'align': 'right'},
            {'key': 'net', 'label': 'Net payable', 'kind': MONEY, 'align': 'right'},
        ],
        'rows': rows,
        'totals': totals if rows else None,
        'aging': None,
        'note': 'Payable policies only (reconciled or calculated). Net payable '
                '= gross referral + GST - TDS; a held or mismatched figure is '
                'withheld and reported under Pending Payout, never here.',
        'blocked': None,
    }


# ---------------------------------------------------------------------------
# Report 2 - Insurance Company Commission
# ---------------------------------------------------------------------------

def _insurer_commission(records):
    """Per-insurer: referral paid out (net payable) vs commission received from
    the insurer + the margin, over the RECONCILED rows that carry both figures.
    A payable policy with no insurer MIS yet is counted under 'Awaiting MIS' and
    its commission stays a dash (never assumed - NO SILENT WRONG PAYOUT)."""
    settled = OrderedDict()   # insurer -> [items]
    awaiting = {}             # insurer -> count of payable-but-unreceived

    for r in sorted(records, key=lambda x: x.policy.insurer):
        insurer = r.policy.insurer
        item = payouts.latest_reconciliation(r)
        if (item is not None and item.incoming_commission is not None
                and item.outgoing_commission is not None):
            settled.setdefault(insurer, []).append(item)
        elif r.net_payable is not None:
            # A computed payout with no insurer commission received yet
            # (calculated, or not-found in the MIS). A no-figure motor / no-rate
            # HOLD (net_payable None) is NOT an insurer-commission question, so
            # it is neither settled nor awaiting here.
            awaiting[insurer] = awaiting.get(insurer, 0) + 1

    rows = []
    tot_out = tot_in = tot_margin = ZERO
    tot_policies = tot_awaiting = 0
    for insurer in sorted(set(settled) | set(awaiting)):
        items = settled.get(insurer, [])
        out = _sum(items, 'outgoing_commission')
        inc = _sum(items, 'incoming_commission')
        margin = _sum(items, 'commission_margin')
        n_awaiting = awaiting.get(insurer, 0)
        has_settled = bool(items)
        rows.append({
            'id': 'insurer-%s' % insurer,
            'status': None,
            'record_id': None,
            'cells': {
                'insurer': insurer,
                'policies': len(items),
                'out': _money(out) if has_settled else None,
                'incoming': _money(inc) if has_settled else None,
                'margin': _money(margin) if has_settled else None,
                'awaiting': n_awaiting,
            },
        })
        tot_out += out
        tot_in += inc
        tot_margin += margin
        tot_policies += len(items)
        tot_awaiting += n_awaiting

    totals = {
        'insurer': 'All insurers',
        'policies': tot_policies,
        'out': _money(tot_out),
        'incoming': _money(tot_in),
        'margin': _money(tot_margin),
        'awaiting': tot_awaiting,
    }
    return {
        'columns': [
            {'key': 'insurer', 'label': 'Insurer', 'kind': TEXT, 'align': 'left'},
            {'key': 'policies', 'label': 'Reconciled', 'kind': INT, 'align': 'right'},
            {'key': 'out', 'label': 'Referral out', 'kind': MONEY, 'align': 'right'},
            {'key': 'incoming', 'label': 'Commission in', 'kind': MONEY, 'align': 'right'},
            {'key': 'margin', 'label': 'Margin', 'kind': MONEY, 'align': 'right'},
            {'key': 'awaiting', 'label': 'Awaiting MIS', 'kind': INT, 'align': 'right'},
        ],
        'rows': rows,
        'totals': totals if rows else None,
        'aging': None,
        'note': 'Compares BeyondSure\'s partner payout (out) against the '
                'commission received from the insurer (in); margin = in - out. '
                'A policy with no insurer MIS row yet is counted under Awaiting '
                'MIS - its commission is a dash, never assumed.',
        'blocked': None,
    }


# ---------------------------------------------------------------------------
# Report 3 - Pending Payout
# ---------------------------------------------------------------------------

def _held_age_days(record, item, cycle):
    """A held record's age in days for the aging bucket. A reconciliation hold
    ages from first_held_cycle (exactly as dashboard._hold_aging does); a
    calc-level HOLD (no reconciliation) ages from the policy's ingestion cycle
    so a motor / no-rate row still buckets honestly."""
    if item is not None and (item.first_held_cycle or item.cycle_month):
        held_from = item.first_held_cycle or item.cycle_month
    else:
        batch = record.policy.ingestion_batch
        held_from = batch.cycle_month if batch is not None else cycle
    return (cycle - held_from).days if held_from else 0


def _pending_payout(records, cycle):
    """The cycle's exception records (payouts composite status hold / mismatch /
    pending) aged into the Dashboard's buckets (0-30 / 31-60 / 61-90 / 90+;
    reuses dashboard._bucket, never a new boundary). Withheld shows the record's
    net_payable, or a dash for a no-computable-figure row (motor OD/TP
    unresolved) - NO SILENT WRONG PAYOUT. DR-1: PENDING (awaiting-insurer) rows
    belong on a PENDING-PAYOUT report by definition - kept in, tagged with their
    own softer status so a report reader tells them from a genuine discrepancy."""
    rows = []
    buckets = OrderedDict((b, [0, ZERO]) for b in
                          ('0-30', '31-60', '61-90', '90+'))
    withheld_total = ZERO
    for r in records:
        ds = payouts.display_status(r)
        if ds not in (payouts.HOLD, payouts.MISMATCH, payouts.PENDING):
            continue
        item = payouts.latest_reconciliation(r)
        bucket = dashboard._bucket(_held_age_days(r, item, cycle))
        cell = buckets[bucket]
        cell[0] += 1
        if r.net_payable is not None:
            cell[1] += r.net_payable
            withheld_total += r.net_payable
        rows.append({
            'id': 'record-%d' % r.id,
            'status': ds,
            'record_id': r.id,
            'cells': {
                'policy_no': r.policy.policy_no,
                'partner': r.policy.partner.name,
                'insurer': r.policy.insurer,
                'product': models.ProductLine(r.policy.product).label,
                'reason': dashboard._attention_reason(r) or '(no reason recorded)',
                'aged': bucket,
                'withheld': _money(r.net_payable),
            },
        })

    aging = [{'bucket': label, 'count': n, 'amount': _money(amt)}
             for label, (n, amt) in buckets.items()]
    totals = {
        'policy_no': 'Total pending',
        'partner': '', 'insurer': '', 'product': '', 'reason': '',
        'aged': '', 'withheld': _money(withheld_total),
    }
    return {
        'columns': [
            {'key': 'policy_no', 'label': 'Policy no.', 'kind': TEXT, 'align': 'left'},
            {'key': 'partner', 'label': 'Partner', 'kind': TEXT, 'align': 'left'},
            {'key': 'insurer', 'label': 'Insurer', 'kind': TEXT, 'align': 'left'},
            {'key': 'product', 'label': 'Product', 'kind': TEXT, 'align': 'left'},
            {'key': 'reason', 'label': 'Reason', 'kind': TEXT, 'align': 'left'},
            {'key': 'aged', 'label': 'Aged', 'kind': TEXT, 'align': 'left'},
            {'key': 'withheld', 'label': 'Withheld', 'kind': MONEY, 'align': 'right'},
            {'key': 'status', 'label': 'Status', 'kind': STATUS, 'align': 'left'},
        ],
        'rows': rows,
        'totals': totals if rows else None,
        'aging': aging,
        'note': 'Policies awaiting insurer commission (non-receipt) or flagged '
                'in reconciliation. Aging reuses the Dashboard buckets over the '
                'first-held cycle. A row with no computable figure (unresolved '
                'motor OD/TP basis) shows a dash - never a fabricated amount.',
        'blocked': None,
    }


# ---------------------------------------------------------------------------
# Report 4 - Error Report
# ---------------------------------------------------------------------------

def _error_kind(item):
    """Classify one flagged reconciliation item into a single error type +
    reason. A commission loss (out >= in) takes priority over a premium
    variance (the money risk is named first); each row states exactly one."""
    if item.incoming_exceeds_outgoing is False:
        return ('Commission loss (out >= in)',
                'Insurer commission does not exceed the partner payout%s.'
                % ('' if item.commission_margin is None
                   else ' (margin %s)' % item.commission_margin))
    if item.premium_matched is False:
        detail = ('premium variance %s' % item.premium_variance
                  if item.premium_variance is not None
                  else 'insurer premium differs')
        return ('MIS mismatch', 'Reconciliation flagged a %s.' % detail)
    return ('MIS mismatch',
            payouts.humanize_hold_reason(item.hold_reason)
            or 'Reconciliation mismatch.')


def _error_report(records, cycle, filters):
    """Every reconciliation mismatch / commission loss for the cycle's records,
    plus duplicate policies surfaced during ingestion. Each row states its type
    and its reason - a scope-honest surface, never a silently dropped error."""
    rows = []
    for r in sorted(records, key=lambda x: x.policy.policy_no):
        item = payouts.latest_reconciliation(r)
        if item is None or item.match_result != models.MatchResult.MISMATCH:
            continue
        kind, detail = _error_kind(item)
        figure = (item.commission_margin
                  if item.incoming_exceeds_outgoing is False
                  else item.premium_variance)
        rows.append({
            'id': 'record-%d' % r.id,
            'status': None,
            'record_id': r.id,
            'cells': {
                'type': kind,
                'policy_no': r.policy.policy_no,
                'partner': r.policy.partner.name,
                'insurer': r.policy.insurer,
                'detail': detail,
                'figure': _money(figure),
            },
        })

    # Duplicate policies (ingestion): rows the M1 consolidation surfaced as a
    # duplicate of an existing policy for a batch in this cycle. Best-effort
    # partner / insurer / product filters over the raw staged values.
    dup_qs = (models.IngestionRow.objects
              .filter(batch__cycle_month=cycle,
                      status=models.IngestionRowStatus.DUPLICATE)
              .select_related('resolved_partner')
              .order_by('batch_id', 'source_row_number'))
    partner_f = (filters.get('partner') or '').strip()
    insurer_f = (filters.get('insurer') or '').strip()
    product_f = (filters.get('product') or '').strip()
    for row in dup_qs:
        partner_name = (row.resolved_partner.name if row.resolved_partner_id
                        else (row.partner_raw or '(unresolved partner)'))
        if partner_f and partner_name != partner_f:
            continue
        if insurer_f and (row.insurer_raw or '') != insurer_f:
            continue
        if product_f and (row.product or '') != product_f:
            continue
        rows.append({
            'id': 'dup-%d' % row.id,
            'status': None,
            'record_id': None,
            'cells': {
                'type': 'Duplicate policy',
                'policy_no': row.policy_no or '(no number)',
                'partner': partner_name,
                'insurer': row.insurer_raw or '',
                'detail': row.reason or 'Duplicate of an existing policy.',
                'figure': None,
            },
        })

    return {
        'columns': [
            {'key': 'type', 'label': 'Type', 'kind': TEXT, 'align': 'left'},
            {'key': 'policy_no', 'label': 'Policy no.', 'kind': TEXT, 'align': 'left'},
            {'key': 'partner', 'label': 'Partner', 'kind': TEXT, 'align': 'left'},
            {'key': 'insurer', 'label': 'Insurer', 'kind': TEXT, 'align': 'left'},
            {'key': 'detail', 'label': 'Reason', 'kind': TEXT, 'align': 'left'},
            {'key': 'figure', 'label': 'Figure', 'kind': MONEY, 'align': 'right'},
        ],
        'rows': rows,
        'totals': None,
        'aging': None,
        'note': 'Reconciliation mismatches and commission losses (out >= in) '
                'for the cycle, plus duplicate policies caught at ingestion. '
                'Each error is surfaced with its reason - never silently '
                'dropped.',
        'blocked': None,
    }


# ---------------------------------------------------------------------------
# Report 5 - GST & TDS
# ---------------------------------------------------------------------------

def _gst_tds(records):
    """Per-partner taxable base (gross referral), GST and TDS over the payable
    policies. GST is re-added only for GST-registered partners (the engine wrote
    0 for the rest); TDS applies to every partner at its entity basis (finance
    2.10). The rate in force is the versioned config the engine used at calc
    time - not restated here (CONFIG, NOT CODE)."""
    payable = [r for r in records
               if payouts.display_status(r) in dashboard.PAYABLE_STATUSES
               and r.net_payable is not None]

    by_partner = OrderedDict()
    for r in sorted(payable, key=lambda x: x.policy.partner.name):
        by_partner.setdefault(r.policy.partner_id, []).append(r)

    rows = []
    for recs in by_partner.values():
        partner = recs[0].policy.partner
        rows.append({
            'id': 'partner-%d' % partner.id,
            'status': None,
            'record_id': None,
            'cells': {
                'partner': partner.name,
                'gst_registered': 'Yes' if partner.gst_registered else 'No',
                'tds_basis': models.TdsBasis(partner.tds_basis).label,
                'taxable': _money(_sum(recs, 'gross_referral')),
                'gst': _money(_sum(recs, 'gst_amount')),
                'tds': _money(_sum(recs, 'tds_amount')),
            },
        })

    totals = {
        'partner': 'All partners', 'gst_registered': '', 'tds_basis': '',
        'taxable': _money(_sum(payable, 'gross_referral')),
        'gst': _money(_sum(payable, 'gst_amount')),
        'tds': _money(_sum(payable, 'tds_amount')),
    }
    return {
        'columns': [
            {'key': 'partner', 'label': 'Partner', 'kind': TEXT, 'align': 'left'},
            {'key': 'gst_registered', 'label': 'GST reg.', 'kind': TEXT, 'align': 'left'},
            {'key': 'tds_basis', 'label': 'TDS basis', 'kind': TEXT, 'align': 'left'},
            {'key': 'taxable', 'label': 'Taxable base', 'kind': MONEY, 'align': 'right'},
            {'key': 'gst', 'label': 'GST', 'kind': MONEY, 'align': 'right'},
            {'key': 'tds', 'label': 'TDS', 'kind': MONEY, 'align': 'right'},
        ],
        'rows': rows,
        'totals': totals if rows else None,
        'aging': None,
        'note': 'GST is re-added only for GST-registered partners (18% on the '
                'gross referral, versioned config); a non-registered partner\'s '
                'GST is 0. TDS applies to every partner on the gross referral, '
                'at the partner\'s entity basis.',
        'blocked': None,
    }


# ---------------------------------------------------------------------------
# Report 6 - Zero-Payout Sweep (W-1)
# ---------------------------------------------------------------------------

def _zero_payout(records):
    """Every record asserting a payable figure that pays NOTHING on a
    non-zero premium - the one shape that is silent (core.zero_sweep is the
    single source of what counts as a zero and why). Unexplained findings
    sort first; the deliberate NIL is present but marked, never hidden.

    There is no money TOTAL here on purpose: the payable column is all
    zeroes, so a totals row would read '0.00' and imply nothing is wrong.
    The total that matters is PREMIUM AT RISK, and it is stated in the
    note where a human reads it."""
    result = zero_sweep.sweep(records)
    rows = [{
        'id': 'record-%d' % r['record_id'],
        # Deliberately no composite status chip: display_status would show
        # these as calculated/reconciled - exactly the reassurance that
        # makes them dangerous. The finding's own kind carries the meaning.
        'status': None,
        'record_id': r['record_id'],
        'cells': {
            'policy_no': r['policy_no'],
            'partner': r['partner'],
            'insurer': r['insurer'],
            'product': r['product_label'],
            'premium': _money(r['net_premium']),
            'rate': _money(r['rate_used']),
            'payout': _money(r['net_payable']),
            'finding': ('Explained (rule)' if r['explained']
                        else r['kind_label']),
            'provenance': r['provenance'],
        },
    } for r in result['rows']]

    totals = result['totals']
    if rows:
        note = ('%d policy/policies carrying Rs %s of net premium computed to '
                'a ZERO payout. %d are UNEXPLAINED (Rs %s of premium) - a '
                'grid cell resolved to a zero rate, which pays nothing '
                'without raising a hold. Confirm every one with finance '
                'BEFORE approval: a zero nobody looked at is the failure '
                'mode, a zero finance confirms is fine.'
                % (totals['policies'], totals['net_premium'],
                   totals['unexplained'], totals['net_premium_unexplained']))
    else:
        note = ('No zero-payout policies on this cycle - every policy with a '
                'premium computed a payout, or is on HOLD and surfaced '
                'elsewhere.')

    return {
        'columns': [
            {'key': 'policy_no', 'label': 'Policy no', 'kind': TEXT, 'align': 'left'},
            {'key': 'partner', 'label': 'Partner', 'kind': TEXT, 'align': 'left'},
            {'key': 'insurer', 'label': 'Insurer', 'kind': TEXT, 'align': 'left'},
            {'key': 'product', 'label': 'Product', 'kind': TEXT, 'align': 'left'},
            {'key': 'premium', 'label': 'Net premium', 'kind': MONEY, 'align': 'right'},
            {'key': 'rate', 'label': 'Rate %', 'kind': PERCENT, 'align': 'right'},
            {'key': 'payout', 'label': 'Net payable', 'kind': MONEY, 'align': 'right'},
            {'key': 'finding', 'label': 'Finding', 'kind': TEXT, 'align': 'left'},
            {'key': 'provenance', 'label': 'Where the rate came from', 'kind': TEXT, 'align': 'left'},
        ],
        'rows': rows,
        'totals': None,
        'aging': None,
        'note': note,
        'blocked': None,
    }


# ---------------------------------------------------------------------------
# Report 7 - Recovery Amount (scope-honest BLOCKED)
# ---------------------------------------------------------------------------

def _recovery():
    """No data home and no written rule (GAP-S5a): the recovery / clawback data
    model is undesigned and the cancellation-recovery rule is unwritten, so this
    report renders a BLOCKED state rather than a fabricated table (NO SILENT
    WRONG PAYOUT extends to reports - an empty honest state beats an invented
    one)."""
    return {
        'columns': [],
        'rows': [],
        'totals': None,
        'aging': None,
        'note': None,
        'blocked': {
            'gap': 'GAP-S5a',
            'reason': 'Recovery amounts have no data home and no written rule '
                      'yet.',
            'detail': 'A recovery / clawback figure needs a source model '
                      '(cancellations, negative commission) and a finance-'
                      'approved recovery rule. Both are open (GAP-S5a) - '
                      'designing them is a separate, gated task. Until then '
                      'this report shows nothing rather than an invented '
                      'number.',
        },
    }


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

_BUILDERS = {
    PARTNER_PAYOUT: lambda recs, cycle, filters: _partner_payout(recs),
    INSURER_COMMISSION: lambda recs, cycle, filters: _insurer_commission(recs),
    PENDING_PAYOUT: lambda recs, cycle, filters: _pending_payout(recs, cycle),
    ERROR_REPORT: lambda recs, cycle, filters: _error_report(recs, cycle, filters),
    GST_TDS: lambda recs, cycle, filters: _gst_tds(recs),
    ZERO_PAYOUT: lambda recs, cycle, filters: _zero_payout(recs),
    RECOVERY: lambda recs, cycle, filters: _recovery(),
}


def build_report(key, cycle, filters=None):
    """Build one report's full payload for `cycle` (a first-of-month date) under
    the optional partner / insurer / product filters. Raises KeyError for an
    unknown key (the view maps it to a 404). The Recovery report ignores the
    scope and returns its BLOCKED state."""
    if key not in _BUILDERS:
        raise KeyError(key)
    filters = filters or {}
    meta = _META_BY_KEY[key]
    if key == RECOVERY:
        body = _recovery()
    else:
        records = filtered_scope(cycle, filters)
        body = _BUILDERS[key](records, cycle, filters)
    payload = {
        'key': key,
        'title': meta['title'],
        'short_label': meta['short_label'],
        'description': meta['description'],
        'cycle': cycle.strftime('%Y-%m'),
    }
    payload.update(body)
    return payload
