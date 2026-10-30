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

The Recovery Amount report (GAP-S5a R1 / D-61, s107 follow-on 35) reads
core.recoveries: one row per cancellation recovered in the cycle, the partner
leg copied from what was paid and the insurer leg stated or a dash. It was a
scope-honest BLOCKED state until the data home existed; `blocked` is None now.

Each report payload is a self-describing table:
  {columns: [{key,label,kind,align}], rows: [{id,status?,record_id?,cells:{}}],
   totals: {} | None, aging: [] | None, note: str | None, blocked: {} | None}
so the React screen renders every report from one generic table component.
"""
from collections import OrderedDict
from decimal import Decimal

from core import (dashboard, models, payout_carry, payout_holds, payouts,
                  zero_sweep)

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
# The E7 hold view of a cycle (SPRINT_PAYOUT_GUARDS slice 3)
# ---------------------------------------------------------------------------
# These reports summed the raw stored net_payable while invoices.py applies the
# 50/50 renewal hold - so the Partner Payout MIS stated the FULL amount for a
# held health renewal while the actual payout was half. Every payable figure
# now foots from the SAME per-record contribution invoices._totals uses, and a
# partner whose plan REFUSES shows dashes with the reason in the note, never an
# overstated figure (NO SILENT WRONG PAYOUT, applied to reports).

def _payable_of(records):
    """The payable subset of a scope (the same rule the Dashboard and the
    invoices service apply - dashboard.PAYABLE_STATUSES, imported)."""
    return [r for r in records
            if payouts.display_status(r) in dashboard.PAYABLE_STATUSES
            and r.net_payable is not None]


def _hold_view(cycle, records):
    """(payable, plan, blocked, blocked_ids) for a report's scope. Derived ONCE
    per report build so every row, every total and the note agree."""
    payable = _payable_of(records)
    plan, blocked = payout_holds.plans_for_scope(cycle, records, payable)
    return (payable, plan, blocked,
            payout_holds.blocked_record_ids(records, blocked))


def _contrib_sum(records, plan, key):
    """Sum one figure over `records` at its E7 CONTRIBUTION (the paid-half
    figures for a 50/50-held record, the stored figures otherwise) - the same
    payout_holds.contribution a real batch foots with. Python-summed."""
    total = ZERO
    for r in records:
        value = payout_holds.contribution(r, plan)[key]
        if value is not None:
            total += value
    return total


def _held_sum(records, plan):
    """The withheld gross over `records` (0 when nothing is held)."""
    if not plan:
        return ZERO
    return sum((plan[r.id].held_gross for r in records if r.id in plan), ZERO)


def _blocked_note(blocked, partners_by_id):
    """The sentence a report appends when one or more partners' hold plans
    refused: each partner NAMED with ITS OWN verbatim reason. Never a bare
    'some rows are missing' - a reader must be able to go and fix it - and
    never one partner's reason printed over another's, because two partners can
    refuse for different causes (an unconfigured percentage vs a record that
    failed the consistency belt) and the remedies differ."""
    if not blocked:
        return ''
    pairs = sorted((partners_by_id.get(pid, str(pid)), reason)
                   for pid, reason in blocked.items())
    return (' WITHHELD FROM THIS TABLE: %d partner(s) show dashes because the '
            '50/50 renewal-hold rule fires for them but cannot be derived, so '
            'no payable figure is defensible. %s'
            % (len(pairs),
               ' '.join('%s: %s' % (name, reason) for name, reason in pairs)))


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
UNMATCHED_STATEMENT = 'unmatched-statement-rows'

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
     'description': 'Cancellations recovered in the cycle: the referral paid '
                    'on each cancelled policy, coming back from the partner '
                    '(D-46: the month after), and what the insurer took '
                    'back, when stated. A policy cancelled before it was '
                    'paid is held instead - a dash, nothing to recover.'},
    # UNMATCHED-STMT-REPORT-1 (Pooja, mail 2026-10-30, item 6).
    {'key': UNMATCHED_STATEMENT, 'short_label': 'Unmatched',
     'title': 'Unmatched Statement Rows',
     'description': 'Every insurer statement row of the month that no Concord '
                    'record took, with the insurer\'s figures, the reason, and '
                    'where that policy number is in Concord.'},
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

def _partner_payout(records, cycle):
    """Per-partner payable totals (reconciled + calculated, non-withheld). Each
    column is summed in Python from the stored per-row Decimals. Under D-1
    round-at-END (s55) every stored figure is quantized INDEPENDENTLY, so
    gross + GST - TDS can differ from net by a paisa per row at the partner /
    grand-total level (net stays the authoritative per-row engine sum). The
    OUTBOUND documents surface that delta as an explicit rounding_adjustment
    line (invoices._rounding_adjustment); this INTERNAL report presents the
    raw sums - a presentation rule here would be a new finance decision.

    Slice 3: every figure is the E7 CONTRIBUTION, so this report states what
    the partner is actually paid, and the withheld half gets its own column
    rather than vanishing from a smaller number."""
    payable, plan, blocked, blocked_ids = _hold_view(cycle, records)

    by_partner = OrderedDict()
    partners_by_id = {}
    for r in sorted(payable, key=lambda x: x.policy.partner.name):
        by_partner.setdefault(r.policy.partner.name, []).append(r)
        partners_by_id[r.policy.partner_id] = r.policy.partner.name

    priced = [r for r in payable if r.id not in blocked_ids]
    rows = []
    for name, recs in by_partner.items():
        # A partner whose hold plan refused has NO derivable payable figure:
        # every money cell is a dash and the note names it. The full figure
        # would overstate what the rule allows - the exact defect this fixes.
        if any(r.id in blocked_ids for r in recs):
            cells = {'partner': name, 'policies': len(recs), 'gross': None,
                     'gst': None, 'tds': None, 'net': None, 'withheld': None}
        else:
            held = _held_sum(recs, plan)
            cells = {
                'partner': name,
                'policies': len(recs),
                'gross': _money(_contrib_sum(recs, plan, 'gross')),
                'gst': _money(_contrib_sum(recs, plan, 'gst')),
                'tds': _money(_contrib_sum(recs, plan, 'tds')),
                'net': _money(_contrib_sum(recs, plan, 'net')),
                'withheld': _money(held) if held else None,
            }
        rows.append({'id': 'partner-%s' % name, 'status': None,
                     'record_id': None, 'cells': cells})

    held_total = _held_sum(priced, plan)
    totals = {
        'partner': 'All partners',
        'policies': len(priced),
        'gross': _money(_contrib_sum(priced, plan, 'gross')),
        'gst': _money(_contrib_sum(priced, plan, 'gst')),
        'tds': _money(_contrib_sum(priced, plan, 'tds')),
        'net': _money(_contrib_sum(priced, plan, 'net')),
        'withheld': _money(held_total) if held_total else None,
    }
    return {
        'columns': [
            {'key': 'partner', 'label': 'Partner', 'kind': TEXT, 'align': 'left'},
            {'key': 'policies', 'label': 'Policies', 'kind': INT, 'align': 'right'},
            {'key': 'gross', 'label': 'Gross referral', 'kind': MONEY, 'align': 'right'},
            {'key': 'gst', 'label': 'GST', 'kind': MONEY, 'align': 'right'},
            {'key': 'tds', 'label': 'TDS', 'kind': MONEY, 'align': 'right'},
            {'key': 'net', 'label': 'Net payable', 'kind': MONEY, 'align': 'right'},
            {'key': 'withheld', 'label': 'Withheld (50/50)', 'kind': MONEY,
             'align': 'right'},
        ],
        'rows': rows,
        'totals': totals if rows else None,
        'aging': None,
        'note': ('Payable policies only (reconciled or calculated). Net payable '
                 '= gross referral + GST - TDS on the amount ACTUALLY PAID: a '
                 'health renewal under the 50/50 rule contributes its paid '
                 'half, and the withheld half is stated in its own column, '
                 'never folded away. A held or mismatched figure is reported '
                 'under Pending Payout, never here.'
                 + _blocked_note(blocked, partners_by_id)),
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
                'MIS - its commission is a dash, never assumed. The Excel '
                'download adds a Policies sheet: the same comparison, one '
                'line per policy.',
        'blocked': None,
        'detail': gap_analysis_detail(records),
    }


# GAP-XLSX-1 (finance, 2026-10-08: "We should have an option to download the
# Gap Analysis in Excel format"). The Insurer report is the gap analysis per
# insurer; its Excel download also carries this - the same comparison ONE
# LINE PER POLICY, so a figure on the summary can be traced to its policies.
# Read-only: every value is a stored figure of the record or of its current
# reconciliation; nothing is derived here but the words in two columns.
GAP_AWAITING = 'Awaiting statement'
GAP_NO_FIGURE = 'No payout figure (on hold)'
GAP_SHEET_TITLE = 'Policies'


def _gap_statement(record, item):
    if item is None:
        return GAP_NO_FIGURE if record.net_payable is None else GAP_AWAITING
    return models.MatchResult(item.match_result).label


def _gap_hold(item):
    if item is None or not item.hold_state:
        return ''
    if item.hold_state == models.HoldState.OPEN:
        return 'On hold'
    if item.hold_state == models.HoldState.RELEASED:
        return 'Released'
    return ''


def gap_analysis_detail(records):
    """The per-policy sheet of the gap analysis: for every policy in scope,
    what Concord pays the partner (out), what the insurer paid (in), the
    margin, what the statement check said and whether the payout is on hold.
    A figure that is not there stays empty - never 0."""
    rows = []
    for r in sorted(records, key=lambda x: (x.policy.insurer,
                                             x.policy.partner.name,
                                             x.policy.policy_no)):
        item = payouts.latest_reconciliation(r)
        out = (item.outgoing_commission if item is not None
               and item.outgoing_commission is not None else r.net_payable)
        rows.append({
            'id': 'gap-%s' % r.pk,
            'status': None,
            'record_id': r.pk,
            'cells': {
                'insurer': r.policy.insurer,
                'partner': r.policy.partner.name,
                'policy_no': r.policy.policy_no,
                'product': r.policy.product,
                'net_premium': _money(r.policy.net_premium),
                'out': _money(out) if out is not None else None,
                'incoming': (_money(item.incoming_commission)
                             if item is not None
                             and item.incoming_commission is not None
                             else None),
                'margin': (_money(item.commission_margin)
                           if item is not None
                           and item.commission_margin is not None else None),
                'statement': _gap_statement(r, item),
                'hold': _gap_hold(item),
                'reason': (item.hold_reason if item is not None else ''),
            },
        })
    return {
        'title': GAP_SHEET_TITLE,
        'columns': [
            {'key': 'insurer', 'label': 'Insurer', 'kind': TEXT, 'align': 'left'},
            {'key': 'partner', 'label': 'Partner', 'kind': TEXT, 'align': 'left'},
            {'key': 'policy_no', 'label': 'Policy no.', 'kind': TEXT, 'align': 'left'},
            {'key': 'product', 'label': 'Product', 'kind': TEXT, 'align': 'left'},
            {'key': 'net_premium', 'label': 'Net premium', 'kind': MONEY, 'align': 'right'},
            {'key': 'out', 'label': 'Referral out', 'kind': MONEY, 'align': 'right'},
            {'key': 'incoming', 'label': 'Commission in', 'kind': MONEY, 'align': 'right'},
            {'key': 'margin', 'label': 'Margin', 'kind': MONEY, 'align': 'right'},
            {'key': 'statement', 'label': 'Statement check', 'kind': TEXT, 'align': 'left'},
            {'key': 'hold', 'label': 'Payout hold', 'kind': TEXT, 'align': 'left'},
            {'key': 'reason', 'label': 'Reason', 'kind': TEXT, 'align': 'left'},
        ],
        'rows': rows,
        'note': 'One line per policy in the cycle. Referral out is what '
                'Concord pays the partner; Commission in is what the insurer '
                'statement shows; Margin = in - out. An empty cell means the '
                'figure is not there yet, never zero.',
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
    # F-9b: the labels come from dashboard.AGING_BUCKETS (read at call time,
    # never copied) - the same tuple _bucket's return values are drawn from.
    buckets = OrderedDict((b, [0, ZERO]) for b in dashboard.AGING_BUCKETS)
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

    # LATE-RELEASE-1: a policy released after its partner's payout closed
    # is pending too - nothing is paying it until the partner's next payout
    # is generated. Listed with its TRUE status (presentation reclassifies
    # nothing) and the sentence that says what it is waiting for; the
    # figure is what its own month's rules will pay.
    in_scope = {r.id for r in records}
    for r, net, why in payout_carry.waiting_rows(cycle):
        if r.id not in in_scope:
            continue
        item = payouts.latest_reconciliation(r)
        bucket = dashboard._bucket(_held_age_days(r, item, cycle))
        cell = buckets[bucket]
        cell[0] += 1
        if net is not None:
            cell[1] += net
            withheld_total += net
        rows.append({
            'id': 'record-%d' % r.id,
            'status': payouts.display_status(r),
            'record_id': r.id,
            'cells': {
                'policy_no': r.policy.policy_no,
                'partner': r.policy.partner.name,
                'insurer': r.policy.insurer,
                'product': models.ProductLine(r.policy.product).label,
                'reason': why,
                'aged': bucket,
                'withheld': _money(net),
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
                'in reconciliation, and policies released after the '
                'payout for their partner closed - those wait for the next '
                'payout to that partner. Aging reuses the Dashboard buckets over the '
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

def _gst_tds(records, cycle):
    """Per-partner taxable base (gross referral), GST and TDS over the payable
    policies. GST is re-added only for GST-registered partners (the engine wrote
    0 for the rest); TDS applies to every partner at its entity basis (finance
    2.10). The rate in force is the versioned config the engine used at calc
    time - not restated here (CONFIG, NOT CODE).

    Slice 3: the base is the amount ACTUALLY PAID. A 50/50-held health renewal
    is taxed on its paid half (Q3, Pooja 2026-08-05 - GST and TDS are computed
    on the half paid, because anything else creates a mismatch during filing),
    so this report and the payout advice state the same taxable value."""
    payable, plan, blocked, blocked_ids = _hold_view(cycle, records)

    by_partner = OrderedDict()
    partners_by_id = {}
    for r in sorted(payable, key=lambda x: x.policy.partner.name):
        by_partner.setdefault(r.policy.partner_id, []).append(r)
        partners_by_id[r.policy.partner_id] = r.policy.partner.name

    priced = [r for r in payable if r.id not in blocked_ids]
    rows = []
    for recs in by_partner.values():
        partner = recs[0].policy.partner
        if any(r.id in blocked_ids for r in recs):
            money = {'taxable': None, 'gst': None, 'tds': None}
        else:
            money = {
                'taxable': _money(_contrib_sum(recs, plan, 'gross')),
                'gst': _money(_contrib_sum(recs, plan, 'gst')),
                'tds': _money(_contrib_sum(recs, plan, 'tds')),
            }
        cells = {
            'partner': partner.name,
            'gst_registered': 'Yes' if partner.gst_registered else 'No',
            'tds_basis': models.TdsBasis(partner.tds_basis).label,
        }
        cells.update(money)
        rows.append({'id': 'partner-%d' % partner.id, 'status': None,
                     'record_id': None, 'cells': cells})

    totals = {
        'partner': 'All partners', 'gst_registered': '', 'tds_basis': '',
        'taxable': _money(_contrib_sum(priced, plan, 'gross')),
        'gst': _money(_contrib_sum(priced, plan, 'gst')),
        'tds': _money(_contrib_sum(priced, plan, 'tds')),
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
        # GST-NOTE-1 (s107 follow-on 45): the rate is versioned config, so
        # this sentence names WHERE it comes from, never its current value.
        'note': ('GST is re-added only for GST-registered partners (at the '
                 'versioned GST rate, on the gross referral); a non-registered '
                 'partner\'s GST is 0. TDS applies to every partner on the '
                 'gross referral, at the partner\'s entity basis. The taxable '
                 'base is the amount ACTUALLY PAID - a health renewal under '
                 'the 50/50 rule is taxed on its paid half, matching the '
                 'payout advice.'
                 + _blocked_note(blocked, partners_by_id)),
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

def _recovery(cycle, filters):
    """GAP-S5a R1 / D-61: the table lives in core.recoveries (the data home).
    Function-local import: recoveries imports ingestion + ledger for its
    role sets, and this module is imported by dashboard consumers - keeping
    the edge local cannot invert the layering. Until s107 follow-on 35 this
    returned a BLOCKED state; the honest empty state now is an empty TABLE
    for a cycle with no cancellations, never an invented row."""
    from core import recoveries
    return recoveries.report_body(cycle, filters)


def _unmatched(cycle, filters):
    """UNMATCHED-STMT-REPORT-1: the table lives in core.statement_rows (the
    statement rows' plain-words home). Function-local import, as _recovery."""
    from core import statement_rows
    return statement_rows.unmatched_report(cycle, filters)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

_BUILDERS = {
    PARTNER_PAYOUT: lambda recs, cycle, filters: _partner_payout(recs, cycle),
    INSURER_COMMISSION: lambda recs, cycle, filters: _insurer_commission(recs),
    PENDING_PAYOUT: lambda recs, cycle, filters: _pending_payout(recs, cycle),
    ERROR_REPORT: lambda recs, cycle, filters: _error_report(recs, cycle, filters),
    GST_TDS: lambda recs, cycle, filters: _gst_tds(recs, cycle),
    ZERO_PAYOUT: lambda recs, cycle, filters: _zero_payout(recs),
    RECOVERY: lambda recs, cycle, filters: _recovery(cycle, filters),
    UNMATCHED_STATEMENT: lambda recs, cycle, filters: _unmatched(cycle, filters),
}


def build_report(key, cycle, filters=None):
    """Build one report's full payload for `cycle` (a first-of-month date) under
    the optional partner / insurer / product filters. Raises KeyError for an
    unknown key (the view maps it to a 404). Every report, the Recovery
    report included since s107 follow-on 35, goes through the same scope and
    filters."""
    if key not in _BUILDERS:
        raise KeyError(key)
    filters = filters or {}
    meta = _META_BY_KEY[key]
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
