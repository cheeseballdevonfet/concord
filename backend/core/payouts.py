"""Master Payout read projection (M3 output surface - spec UI_STRUCTURE screen
5, the primary workspace).

READ-ONLY over the engine's already-computed CommissionRecords. This module
RENDERS figures + provenance and DERIVES a composite display status; it computes
NO money and never recomputes a blessed figure - engine.py is deliberately NOT
imported here (seam (a) untouched). NO SILENT WRONG PAYOUT: a HELD / unresolved
record keeps its NULL money (the API serves null; the UI shows a dash + the
reason), never a fabricated number.

The row/segment status is COMPOSITE and is single-sourced HERE so every surface
agrees (FULL-CHAIN PROPAGATION): CommissionStatus (a calc-level HOLD) combined
with the latest ReconciliationItem's MatchResult + payout-hold lifecycle. It
maps onto the design's row vocabulary:

    reconciled | pending | hold | mismatch | calculated (a payable not yet
    reconciled)

The composite reads only single-source enums (CommissionStatus / MatchResult /
HoldState / ApprovalStep) and redeclares none of them.
"""
import re

from django.utils import timezone

from core import models, normalize


# ---------------------------------------------------------------------------
# AUD-D1-004 (s87): presentation-only humanisation of stored hold reasons.
# A stored reason can carry internal enum tokens - the engine's bracketed
# '[CATEGORY] ...' ResolveHoldCategory prefix and grid-key fragments like
# 'partner_type=TYPE_1' / 'product=HEALTH'. The audit proved nothing parses
# the bracket prefix (AUD-2ND-004), so stripping it for display is safe.
#
# THE BOUNDARY IS DELIBERATE (recorded so a future reader does not "fix"
# the asymmetry into inconsistency):
#   HUMANISED - the surfaces a CLIENT or a non-technical reader sees: the
#     Pending Payout + Error report cells, the Partner-MIS held-row payload
#     and its blocked-reason note (all via dashboard._attention_reason),
#     the dashboard needs-attention feed, and the .xlsx exports built FROM
#     those payloads.
#   VERBATIM - the INTERNAL provenance surfaces, which must show exactly
#     what is stored: the payout drawer (payout_row below), the
#     Reconciliation table / hold queue and the Master Payout row
#     serializers, and the append-only AuditLog.
# The STORED reason is the source of truth and never changes either way.
# ---------------------------------------------------------------------------

# The client's own words for the partner types (their API's partner_type
# field, finance 2.10: Regular = TYPE_1, SAAS = TYPE_2). NOT the TextChoices
# labels - those are internal ('Type 1 (current)'); a wiring test pins these
# words to vendor_sync._WIRE_PARTNER_TYPES so the vocabularies cannot drift.
_PARTNER_TYPE_DISPLAY = {
    models.PartnerType.TYPE_1: 'Regular',
    models.PartnerType.TYPE_2: 'SAAS',
}

# Strip ONLY a known resolver-category prefix - an arbitrary leading
# bracket in a human-typed reason is content, not a token.
#
# WHY THIS SURVIVED AUD-2ND-012 (s107 follow-on 54), which expected it to
# become dead and go. Since that commit the engine writes the category to
# CommissionRecord.hold_category and stores a CLEAN reason, and migration
# 0039 back-parses every stored prefix out of the existing rows - so on a
# fully migrated instance this regex matches nothing. It stays because the
# window where it still matters is real and is not hypothetical: between a
# deploy and its migrate, and for any row 0039 skipped (a reason whose
# leading bracket is not a known category - deliberately left alone), a
# prefixed reason can still reach a client-facing cell. A defensive strip
# whose input can still exist is not dead code; deleting it would be the
# tidy-up that produces the regression.
_CATEGORY_PREFIX_RE = re.compile(
    r'^\[(?:%s)\]\s*' % '|'.join(
        re.escape(v) for v in models.ResolveHoldCategory.values))

# A transaction type is a bare string constant with no label of its own
# (normalize.TRANSACTION_TYPES is the single source), so the display word is
# DERIVED from the value rather than redeclared beside it - 'CODE_CHANGE'
# becomes 'Code change'. Deriving keeps one source; a second list would be
# free to drift.
def _transaction_word(value):
    return value.replace('_', ' ').capitalize()


# token -> plain word, derived from the single-source choice sets (never a
# redeclared vocabulary): ProductLine labels, the client partner-type words,
# the TDS-basis labels and the transaction types.
#
# AUD-D1-004 / AUD-D1-012 (s107 follow-on 57): the last two families were
# missing, and both appear as field=TOKEN pairs on the SAME client-facing
# cells - 'No TDS % configured for tds_basis=ORGANISATION' from
# engine/rate_resolver, and 'business_type=PORTABILITY' inside the grid-key
# fragment a resolver hold quotes. Measured on the real held records, not
# reasoned.
_REASON_TOKEN_WORDS = tuple(
    (member.value, label)
    for member, label in (
        [(m, m.label) for m in models.ProductLine]
        + [(m, m.label) for m in models.TdsBasis]
        + list(_PARTNER_TYPE_DISPLAY.items()))
    if label != member.value) + tuple(
    (value, _transaction_word(value))
    for value in normalize.TRANSACTION_TYPES
    if _transaction_word(value) != value)

# Anchored to a 'key=' prefix ON PURPOSE (s87 review find): the tokens only
# ever appear client-facing as grid-key fragments ('product=HEALTH',
# 'partner_type=TYPE_1' - grids.py's reason template). An unanchored \bTOKEN\b
# also rewrote ALL-CAPS source spellings quoted VERBATIM inside a reason
# ("Unresolved insurer 'STAR HEALTH ALLIED'"), misquoting the exact string
# the operator is being asked to go and fix.
_REASON_TOKEN_RES = tuple(
    (re.compile(r'(?<==)%s\b' % re.escape(token)), word)
    for token, word in _REASON_TOKEN_WORDS)


# The transaction gate names the whole vocabulary by printing
# list(normalize.TRANSACTION_TYPES), which renders as a Python list repr -
# "not one of ['FRESH', 'PORTABILITY', 'RENEWAL', 'CODE_CHANGE']" - in a
# sentence a client reads. Fixed HERE rather than at the source because the
# source is inside the md5-frozen compute region and a cosmetic string is
# not worth a re-bless. Built from the same single source, so a new member
# joins the sentence automatically.
_TRANSACTION_LIST_RE = re.compile(
    r'\[' + r',\s*'.join(
        r"'%s'" % re.escape(v) for v in normalize.TRANSACTION_TYPES) + r'\]')
_TRANSACTION_LIST_WORDS = ', '.join(
    _transaction_word(v) for v in normalize.TRANSACTION_TYPES[:-1])
if len(normalize.TRANSACTION_TYPES) > 1:
    _TRANSACTION_LIST_WORDS += ' or ' + _transaction_word(
        normalize.TRANSACTION_TYPES[-1])


def humanize_hold_reason(reason):
    """The display form of a stored hold reason: the resolver-category
    prefix stripped, enum tokens swapped for plain words in place, and the
    transaction vocabulary printed as words rather than a Python list. Pure
    string presentation - never persisted, never parsed back.

    WHAT IT DELIBERATELY LEAVES ALONE, so nobody "completes" it later:
    an ALL-CAPS token NOT preceded by '=' (s87's review find - an
    unanchored match rewrote source spellings quoted verbatim inside a
    reason, misquoting the exact string an operator was being asked to go
    and fix), and grid ROW identifiers like ROW_HDFC_OPTIMA_SECURE, which
    are what the operator needs to find the row in the book.
    """
    if not reason:
        return reason
    out = _CATEGORY_PREFIX_RE.sub('', reason)
    out = _TRANSACTION_LIST_RE.sub(_TRANSACTION_LIST_WORDS, out)
    for token_re, word in _REASON_TOKEN_RES:
        out = token_re.sub(word, out)
    return out


# The composite display statuses - the Master Payout row + segment vocabulary.
RECONCILED = 'reconciled'
HOLD = 'hold'
MISMATCH = 'mismatch'
# DR-1 (RECON-PENDING): NO insurer MIS row found yet - awaiting the insurer's
# data. A SOFTER state than a mismatch (which is a genuine discrepancy): the
# record stays held, but it is not classed or aged as a discrepancy. Split out
# of HOLD so the UI + dashboard can tell "we are waiting on the insurer" apart
# from "the numbers disagree" and from an upstream calc HOLD.
PENDING = 'pending'
CALCULATED = 'calculated'   # a payable not yet reconciled (awaiting a MIS run)

DISPLAY_LABELS = {
    RECONCILED: 'Reconciled',
    HOLD: 'On Hold',
    MISMATCH: 'Mismatch',
    PENDING: 'Pending',
    CALCULATED: 'Calculated',
}

# The filter segments the list endpoint accepts (design: All / Reconciled / On
# Hold / Mismatch, + DR-1 Pending). 'calculated' is a real state the row
# serializer still reports so a not-yet-reconciled payable is never mislabeled;
# it simply has no dedicated segment and falls only under 'all'.
FILTER_SEGMENTS = ('all', RECONCILED, HOLD, MISMATCH, PENDING)


def latest_reconciliation(record):
    """The record's CURRENT ReconciliationItem - the most recently created one,
    or None if it has never been reconciled. Ordered by (created_at, id) to
    match the recon engine's OWN definition of the current item (recon.py
    reconcile_run picks `prior` via order_by('-created_at', '-id')), so the
    displayed status agrees with the engine even if cycles are reconciled out of
    order (a later run for an earlier cycle_month is still the current one).
    Iterates the (prefetched) relation so a list view costs no extra query per
    row."""
    best = None
    for it in record.reconciliations.all():
        if best is None or (it.created_at, it.id) > (best.created_at, best.id):
            best = it
    return best


def display_status(record, item=None):
    """Composite row status (see module docstring). A calc-level HOLD dominates
    (money is NULL); otherwise the latest reconciliation drives it: an OPEN
    payout hold shows 'mismatch' when the variance is a genuine discrepancy,
    'pending' when NO insurer MIS row was found (awaiting the insurer, DR-1),
    else 'hold' (a defensive fallback); a matched-clean or reviewer-released
    item is 'reconciled'; a payable with no reconciliation yet is 'calculated'."""
    if record.status == models.CommissionStatus.HOLD:
        return HOLD
    if item is None:
        item = latest_reconciliation(record)
    if item is None:
        return CALCULATED
    if item.hold_state == models.HoldState.OPEN:
        if item.match_result == models.MatchResult.NOT_FOUND:
            return PENDING   # no insurer MIS row yet - awaiting the insurer
        if item.match_result == models.MatchResult.MISMATCH:
            return MISMATCH
        return HOLD          # defensive: OPEN holds are only NOT_FOUND/MISMATCH
    # Not on an open hold: matched clean, or released by a reviewer -> cleared.
    return RECONCILED


def step_label(record):
    """The workflow-step sub-label the row shows. A terminal status names
    itself; an in-flight record names its current approval step; a held / not-
    yet-submitted record has no workflow step (blank - never invented)."""
    if record.status == models.CommissionStatus.APPROVED:
        return 'Approved'
    if record.status == models.CommissionStatus.REJECTED:
        return 'Rejected'
    if record.current_step:
        return models.ApprovalStep(record.current_step).label
    return ''


_GRID_PREFIX = {
    models.ProductLine.MOTOR: 'MOT', models.ProductLine.HEALTH: 'HLT',
    models.ProductLine.LIFE: 'LIF', models.ProductLine.SME: 'SME',
    models.ProductLine.TRAVEL: 'TRV',
}


def rate_grid_ref(record):
    """Provenance link for the drawer's 'Rate grid' meta cell: a stable
    id/label for the grid that rated this record, or None if it was never
    rated (HOLD). Records rated by the WIRED D2 path (BLESS step 6) carry
    rate_cell - the label derives from its RateGridVersion; legacy records
    keep the flat rate_grid FK shape (PREFIX-YYYY-MM either way, so the
    Rate Grids screen and the drawer agree)."""
    cell = record.rate_cell
    if cell is not None:
        version = cell.version
        prefix = _GRID_PREFIX.get(version.product, version.product)
        return {
            'id': version.id,
            'label': '%s-%s' % (prefix,
                                version.effective_month.strftime('%Y-%m')),
            'product': version.product,
            'effective_month': version.effective_month,
        }
    # s101: an AGREED candidate reading carries NO single cell (no one row is
    # the truth), but the resolver still recorded WHICH version priced it -
    # read that off applied_rules rather than reporting "never rated".
    applied = record.applied_rules or {}
    version_ref = applied.get('version') or {}
    # ... and the same for a record a terminal RateRule priced (s101 review):
    # it has no cell either, but the resolver recorded WHICH version it
    # consulted before the rule replaced the grid's answer. Gated on the
    # record asserting a figure, so a HOLD keeps reading "never rated".
    priced = record.status in models.MONEY_REQUIRED_STATUSES
    if priced and version_ref.get('id'):
        version = models.RateGridVersion.objects.filter(
            pk=version_ref['id']).first()
        if version is not None:
            prefix = _GRID_PREFIX.get(version.product, version.product)
            return {
                'id': version.id,
                'label': '%s-%s' % (
                    prefix, version.effective_month.strftime('%Y-%m')),
                'product': version.product,
                'effective_month': version.effective_month,
            }
    grid = record.rate_grid
    if grid is None:
        return None
    prefix = _GRID_PREFIX.get(grid.product, grid.product)
    return {
        'id': grid.id,
        'label': '%s-%s' % (prefix, grid.effective_month.strftime('%Y-%m')),
        'product': grid.product,
        'effective_month': grid.effective_month,
    }


def calc_basis_label(record):
    """WHICH premium figure the referral base is - explainability, NOT a
    recompute. Non-motor is always net premium (engine base). MOTOR
    (released s107): a PRICED record names the basis the engine actually
    used - its applied_rules['motor_basis'] provenance, written by the
    step-8 gate - never an assumption; a motor record with no such
    provenance (held before the basis resolved, or priced pre-release)
    stays honestly 'Unresolved (OD vs TP)' (NO SILENT WRONG PAYOUT)."""
    if record.policy.product == models.ProductLine.MOTOR:
        mb = (record.applied_rules or {}).get('motor_basis') or {}
        if mb.get('base_field') == 'od_amount':
            return 'OD premium (finance 1.3)'
        if mb.get('base_field') == 'net_premium':
            return 'Net premium (finance 1.3)'
        return 'Unresolved (OD vs TP)'
    return 'Net premium'


def reconciliation_summary(record, item=None):
    """A read-only projection of the record's latest reconciliation (PROPOSAL
    section 6): the outgoing (Master Payout) figure vs the insurer MIS incoming,
    their margin, the premium variance, and the typed result. None when the
    record has never been reconciled. Every figure is a stored snapshot - no
    value is recomputed here."""
    if item is None:
        item = latest_reconciliation(record)
    if item is None:
        return None

    def money(value):
        # Exact-decimal string (or null), matching every other money field on
        # the payout surfaces - never a lossy float, never a fabricated 0.
        return None if value is None else str(value)

    return {
        'cycle_month': item.cycle_month,
        'match_result': item.match_result,
        'match_result_label': models.MatchResult(item.match_result).label,
        'outgoing_commission': money(item.outgoing_commission),  # Master Payout
        'outgoing_basis': item.outgoing_basis,
        'incoming_commission': money(item.incoming_commission),   # insurer MIS
        'commission_margin': money(item.commission_margin),   # incoming - out
        'insurer_premium': money(item.insurer_premium),
        'premium_variance': money(item.premium_variance),
        'premium_matched': item.premium_matched,
        'payout_hold': item.payout_hold,
        'hold_state': item.hold_state,
        # VERBATIM on purpose (AUD-D1-004): the drawer is the provenance
        # surface - it shows exactly what is stored. Client-facing report/
        # document cells render via humanize_hold_reason instead.
        'hold_reason': item.hold_reason,
        'released_by': (item.released_by.username
                        if item.released_by_id else None),
        'released_at': item.released_at,
    }


def payout_hold_5050(record):
    """The record's ACTIVE payout-layer hold (E7: the 50/50 renewal hold
    derived at batch generation), or None. A read-only projection of the
    CommissionHold row - the drawer's provenance line; nothing recomputed."""
    hold = (models.CommissionHold.objects
            .filter(record=record, status=models.HoldStatus.HELD)
            .select_related('batch')
            .order_by('-id')
            .first())
    if hold is None:
        return None
    return {
        'kind': hold.kind,
        'kind_label': models.HoldKind(hold.kind).label,
        'held_amount': str(hold.held_amount),
        'hold_pct': str(hold.hold_pct),
        'batch_id': hold.batch_id,
        'run_no': hold.batch.run_no,
        'created_at': hold.created_at,
    }


def audit_timeline(record):
    """A REAL, chronologically-ordered event trail for the drawer - assembled
    only from timestamps and actors the system actually has (never fabricated):
    the engine calc/hold, each recorded approval decision, and the latest
    reconciliation + any reviewer release. Returned oldest-first."""
    events = []

    if record.status == models.CommissionStatus.HOLD:
        events.append({'kind': 'hold', 'what': 'Calculation halted - held',
                       'who': 'Engine', 'when': record.created_at})
    else:
        grid = rate_grid_ref(record)
        what = 'Commission calculated'
        if grid is not None:
            what = 'Commission calculated - %s' % grid['label']
        events.append({'kind': 'calc', 'what': what, 'who': 'Engine',
                       'when': record.created_at})

    for a in record.policy.approvals.select_related('actor').all():
        step = models.ApprovalStep(a.step).label if a.step else ''
        decision = models.ApprovalDecision(a.decision).label
        who = a.actor.get_full_name() or a.actor.username if a.actor_id \
            else 'System'
        events.append({'kind': 'approval',
                       'what': '%s - %s' % (decision, step) if step
                       else decision,
                       'who': who, 'when': a.timestamp})

    # E7: the payout-layer withholding is a real recorded event (the
    # CommissionHold row created at batch generation).
    for h in record.payout_holds.all():
        if h.status != models.HoldStatus.HELD:
            continue
        events.append({'kind': 'hold',
                       'what': 'Payout hold - %s%% of gross withheld (%s)'
                       % (h.hold_pct, models.HoldKind(h.kind).label),
                       'who': 'Platform', 'when': h.created_at})

    item = latest_reconciliation(record)
    if item is not None:
        result = models.MatchResult(item.match_result).label
        if item.match_result == models.MatchResult.MATCHED:
            what = 'Reconciled against insurer MIS'
        elif item.match_result == models.MatchResult.MISMATCH:
            what = 'Flagged - MIS variance'
        else:
            what = 'No insurer MIS row found - held'
        events.append({'kind': 'recon', 'what': what, 'who': 'Engine',
                       'when': item.created_at, 'result': result})
        if item.released_at is not None:
            who = (item.released_by.get_full_name() or item.released_by.username
                   if item.released_by_id else 'Reviewer')
            events.append({'kind': 'release', 'what': 'Payout hold released',
                           'who': who, 'when': item.released_at})

    # s102 review (the UI lens): DRF serialises model DateTimeFields in the
    # project time zone while a raw datetime inside this dict was encoded
    # as UTC - the same approval read 11:53 in the decision history and
    # 06:23 in the lifecycle. One clock: local time, here.
    for e in events:
        if e.get('when') is not None:
            e['when'] = timezone.localtime(e['when'])
    events.sort(key=lambda e: e['when'])
    return events


def scope_for_cycle(cycle_month):
    """Every CommissionRecord on this cycle's Master Payout sheet: the records
    whose policy was ingested FOR the cycle, in a stable review order. A
    REJECTED record (an approval kill, GAP-S4a) is excluded - it is not a payout
    row. HOLD records (motor / unresolved rate) are INCLUDED: the sheet SURFACES
    them with a reason, it never hides an unresolved figure."""
    return (models.CommissionRecord.objects
            .filter(policy__ingestion_batch__cycle_month=cycle_month)
            .exclude(status=models.CommissionStatus.REJECTED)
            .select_related('policy', 'policy__partner', 'rate_grid')
            .prefetch_related('reconciliations')
            .order_by('policy__policy_no'))
