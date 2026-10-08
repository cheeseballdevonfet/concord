"""U-10 Partner MIS & Invoices service (spec UI_STRUCTURE screen 8 / M6).

The /invoices screen's read projection + the two outbound-document builders +
the audited generate / stage-for-send writes, over the engine's already-computed
CommissionRecords. This module GROUPS, COUNTS and SUMS and RENDERS documents; it
computes NO money and never recomputes a blessed figure - engine.py is
deliberately NOT imported here (seam (a) untouched). It reuses core.payouts (the
cycle scope + composite display status) and core.dashboard (PAYABLE_STATUSES +
the held-record reason), redeclaring no status enum (FULL-CHAIN PROPAGATION).

Two seams are respected BY CONSTRUCTION:
  * (b) EXTERNAL SENDS - stage_for_send only ever moves a batch to STAGED. There
    is NO dispatch path (no SMTP, no template render, no send); recipient_emails
    record who a future send WOULD reach. Mirrors U-8 Notifications' STAGED.
  * (c) REAL COMMISSION DATA - every batch/invoice row this sprint lands on the
    dev/synthetic seed data.

NO SILENT WRONG PAYOUT, applied throughout: an ON-HOLD partner (no payable
records - a motor OD/TP basis or a slab is unresolved) CANNOT generate a batch;
generate_batch raises a LOUD ValueError rather than fabricate a zero-rupee
document. A held policy is surfaced on the MIS as an em-dash row and EXCLUDED
from the total, never paid on an estimate.

Totals rule (GAP-S1d note / OQ-12b): every total sums the per-row Decimals in
PYTHON (foot-to-the-paise), NEVER a database Sum(). ADVICE FOOT (Pooja
2026-08-03): the documents' cross-column arithmetic foots via an EXPLICIT
signed rounding_adjustment line (D-1 independent per-figure rounding can leave
a paisa gap); net is the anchor and is never adjusted.

Reads (rows, drawer, documents) are computed from the CURRENT cycle scope so
there is ONE code path; generate_batch stores that same computation as a
snapshot on the PayoutBatch (+ the member FKs) so the persisted batch is a real
record. On the synthetic dev data a session's scope is static, so the snapshot
and the live projection agree.
"""
from collections import OrderedDict
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core import (adjustment_lines, dashboard, document_config, documents,
                  invoices_export, payout_carry, recoveries,
                  models, payout_holds, payouts, policy_facts, zero_sweep)

ZERO = Decimal('0')

# The stored documents' MIME type (both outbound artifacts are xlsx). E2
# corrects the old phantom '.pdf' doc_ref - every real artifact is an xlsx.
XLSX_CONTENT_TYPE = ('application/vnd.openxmlformats-officedocument'
                     '.spreadsheetml.sheet')

# --- the outbound instrument (single source; finance-confirmed 2026-07-22) ---
# Ask 7 of the 2026-07-21 progress mail asked which instrument the platform
# raises on the partner's behalf - tax invoice, payout advice, or credit note.
# Finance answered PAYOUT ADVICE. That is a presentation + legal-character
# decision ONLY: the document carries the same figures it always did (taxable
# value, GST, TDS, net payable, reconciling to the MIS to the paise) and the
# money path is untouched (seam (a)). Every label below flows from these two
# tokens - nothing downstream redeclares them.
INSTRUMENT_DOC_TYPE = 'payout_advice'
INSTRUMENT_TITLE = 'Payout Advice - Referral Fees'
INSTRUMENT_LABEL = 'Partner Payout Advice'
# The document NUMBER prefix moves with the instrument (BS-PA-, was BS-RF-).
INSTRUMENT_NO_PREFIX = 'BS-PA'

# --- single-source role gate (server-enforced; the UI mirrors it) ----------
# Generating a partner payout document + staging it for send is a money-adjacent
# outbound action, so it is Finance / Admin only (mirrors the reconciliation
# release + config-write gates). A wrong role is a LOUD 403 BEFORE any write.
INVOICE_GENERATE_ROLES = (models.Role.ADMIN, models.Role.FINANCE)


# SIGNED-INVOICE-1 (Tanish's demo feedback 2026-09-21): the partner signs
# the payout advice they were sent and the signed PDF comes BACK into the
# platform, attached to the batch it signs. Upload is Operations / Finance /
# Admin (the people who handle the partner's paperwork); every role that can
# open the drawer can download the stored copy.
SIGNED_INVOICE_UPLOAD_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                               models.Role.ADMIN)
SIGNED_INVOICE_MAX_BYTES = 10 * 1024 * 1024


def can_upload_signed_invoice(user):
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in SIGNED_INVOICE_UPLOAD_ROLES)


def can_generate_invoices(user):
    """True if `user` may generate / stage a partner payout batch (Finance /
    Admin). The frontend nav + actions mirror this; the server re-enforces."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in INVOICE_GENERATE_ROLES)


# --- s71 LAUNCH-BLOCKERS: UNAPPROVED MONEY IS VISIBLE ----------------------
# _split rides dashboard.PAYABLE_STATUSES (RECONCILED, CALCULATED) - it asks
# whether a figure exists, never whether a human signed it. Until s71 nothing
# in the app could even SEND a record for approval, so a payout package
# carrying zero recorded signatures was the DEFAULT outcome, not a corner case.
#
# DECIDED 2026-08-08 (Tanish, verbatim "For item one, yes, we flag it"): this
# cycle WARNS and RECORDS. The figure does not change and generation is not
# refused - because a hard gate at 95% approved on the 13th would block the
# whole package with no way around it in the window, and with seam (b) closed
# nothing is dispatched either way. What the softer choice costs is a
# governance gap on an internal artifact; what it buys is that the gap is
# undeniable rather than invisible.
#
# Flipping this to True turns the marker into a refusal: generate_batch raises
# BEFORE any write, AND the Generate affordance goes away with its reason
# attached (can_generate / generate_blocked_reason consult it, exactly as the
# E7 hold refusal already does) - so the flip really is this one line, and it
# does not leave an enabled button that 400s on every press. Planned for after
# 2026-08-15, once the chain has been proven on a real cycle.
REQUIRE_APPROVAL_TO_GENERATE = False


# PAY-12, DECIDED 2026-08-15 (Tanish: "i dunno what to do.. decide for me").
# D-20 left this open ON PURPOSE while testing and said it had to be settled
# before a real cycle paid. It is settled here - and the answer is NOT to flip
# the flag above, because generating and staging are different acts:
#
#   GENERATE builds a working document. Ops has to SEE what is owed before
#   anyone signs anything, and a rehearsal that cannot render its own output
#   is not a rehearsal. Refusing it buys nothing - nothing leaves the building
#   from GENERATED - and costs the one view that makes the gap visible. The
#   loud unapproved marker stays exactly where it is.
#
#   STAGE is the platform telling a human READY TO SEND. Because seam (b)
#   means Concord dispatches nothing itself, that handoff is the LAST
#   machine-checkable moment before money leaves; past it the only remaining
#   controls are a person's memory and a marker on a document they may never
#   open. An unsigned figure must not reach it.
#
# Measured on the live database BEFORE flipping it (2026-08-15: every July
# money record then APPROVED, 0 unapproved members - a point-in-time reading,
# not a standing fact; live counts live in the ledger). It can only ever
# REFUSE - it pays nothing, re-foots nothing, and moves no number.
REQUIRE_APPROVAL_TO_STAGE = True


def _approval_block(payable):
    """The generate-blocking reason when approval is REQUIRED and some payable
    member has not completed the chain; None while the flag is False (this
    cycle warns and records instead - a stated decision, not a silent one)."""
    if not REQUIRE_APPROVAL_TO_GENERATE:
        return None
    rows = _unapproved(payable)
    if not rows:
        return None
    return ('%d of %d payable policies carry no completed approval: %s.'
            % (len(rows), len(payable),
               ', '.join(r.policy.policy_no for r in rows)))


def _stage_approval_block(payable):
    """Why staging is refused when a payable member has not completed the
    approval chain - or None (flag off, or everything signed).

    Deliberately NOT the same sentence as `_approval_block`: that one explains
    why a document cannot be BUILT, this one why a built document may not be
    marked READY TO SEND. Both NAME the policies, because "something is
    unapproved" sends a reader hunting through the whole cycle on the one day
    it matters.
    """
    if not REQUIRE_APPROVAL_TO_STAGE:
        return None
    rows = _unapproved(payable)
    if not rows:
        return None
    return (
        'NOT READY TO SEND: %d of %d payable policies have not completed the '
        'approval chain (%s). Staging marks this package ready to send and '
        'the platform dispatches nothing itself, so this is the last point at '
        'which a missing signature can still be caught. The figures are '
        'correct as calculated - the SIGN-OFF is what is missing. Send them '
        'for approval from the Master Payout sheet (or chase the approver '
        'named on each row), then stage.'
        % (len(rows), len(payable),
           ', '.join(r.policy.policy_no for r in rows)))


_UNAPPROVED_PREFIX = (
    'Not yet approved: these policies carry computed figures that have not '
    'completed the approval chain. The amounts are correct as calculated; the '
    'sign-off is what is missing. ')

# The two ways a payable member can be unapproved need DIFFERENT instructions,
# and saying the wrong one wastes a reader's time on the day it matters:
#   - never submitted -> someone sends it from the Master Payout sheet;
#   - mid-chain       -> it HAS signatures (each intermediate APPROVE only
#     advances current_step; only the FINAL step sets status APPROVED), so
#     re-sending is impossible - enqueue refuses a record already in the
#     chain. It needs its named approver, not a re-send.
_NOTE_SEND = ('Send them for approval from the Master Payout sheet before '
              'this package is acted on.')
_NOTE_AWAIT = ('They are already in the approval chain and cannot be re-sent '
               '- they are waiting on the approver at the step named above.')


def _unapproved(payable):
    """The payable members that have NOT completed the approval chain (status
    is not APPROVED), in scope order. Computed in the same Python pass that
    foots the totals - it reads the record's own status and derives nothing
    about money."""
    return [r for r in payable
            if r.status != models.CommissionStatus.APPROVED]


def _unapproved_block(payable):
    """The LOUD marker both documents, the row and the drawer render, or None
    when every payable member is signed (the block is ABSENT, not empty - an
    empty amber box would read as a warning about nothing).

    It SPLITS the two cases, because the remediation differs and a document
    that prints the wrong one is worse than one that prints none."""
    rows = _unapproved(payable)
    if not rows:
        return None
    not_sent, in_chain = [], []
    for r in rows:
        if r.current_step:
            in_chain.append({'policy_no': r.policy.policy_no,
                             'step_label': payouts.step_label(r)})
        else:
            not_sent.append(r.policy.policy_no)

    note = _UNAPPROVED_PREFIX
    if not_sent and in_chain:
        note += ('%d have not been sent for approval yet; %d are part-way '
                 'through the chain. %s %s'
                 % (len(not_sent), len(in_chain), _NOTE_SEND, _NOTE_AWAIT))
    elif not_sent:
        note += _NOTE_SEND
    else:
        note += _NOTE_AWAIT

    return {
        'count': len(rows),
        'total': len(payable),
        # Named, not hinted: a reader must be able to go and fix it.
        'policy_nos': [r.policy.policy_no for r in rows],
        'not_sent': not_sent,
        'in_chain': in_chain,
        'note': note,
    }


# --- the per-partner batch row status vocabulary ---------------------------
# GENERATED / STAGED come straight from a real PayoutBatch; NOT_GENERATED /
# ON_HOLD are DERIVED for a partner with no batch yet (has payable records ->
# generatable; no payable records -> cannot generate, NO SILENT WRONG PAYOUT).
GENERATED = 'generated'
STAGED = 'staged'
NOT_GENERATED = 'not_generated'
ON_HOLD = 'on_hold'

STATUS_LABELS = {
    GENERATED: 'Generated',
    STAGED: 'Staged',
    NOT_GENERATED: 'Not generated',
    ON_HOLD: 'On hold',
}

# The list filter segments (design: All / Ready / On hold). READY = a batch with
# its documents built (generated or staged); a NOT_GENERATED row falls only under
# 'all' (the same convention payouts 'calculated' uses).
FILTER_ALL = 'all'
FILTER_READY = 'ready'
FILTER_HOLD = 'hold'
FILTER_SEGMENTS = (FILTER_ALL, FILTER_READY, FILTER_HOLD)

# Column-kind vocabulary the frontend maps to alignment + formatting (same
# vocabulary the Reports table uses - the MIS document reuses the generic table).
TEXT, INT, MONEY, PERCENT, STATUS = 'text', 'int', 'money', 'percent', 'status'
# MOTOR-MIS-1: a short monochrome word-chip (Net / OD). NOT a status - the
# renderer must never colour it; the export writes it as plain text.
TAG = 'tag'


def _money(value):
    """Exact-decimal string (or null) - never a lossy float, never a coerced 0
    (matches every money field on the payout surfaces)."""
    return None if value is None else str(value)


def _sum(records, attr):
    """Sum an attribute over records in PYTHON (per-row Decimals), skipping
    NULLs - the foot-to-the-paise totals rule (never a DB Sum())."""
    return sum((getattr(r, attr) for r in records
                if getattr(r, attr) is not None), ZERO)


def _cycle_label(cycle):
    """'July 2026' for a first-of-month date (the document date caption)."""
    return cycle.strftime('%B %Y')


# ---------------------------------------------------------------------------
# Scope -> per-partner payable members + held-excluded records
# ---------------------------------------------------------------------------

def _sheet(cycle, partner_id, lock=False):
    """LATE-RELEASE-1: one partner's payout SHEET for the cycle - what this
    payout pays (its own-cycle members, then the policies carried in from an
    earlier cycle), what it holds, and the own-cycle policies it leaves for
    a later payout. payout_carry.sheet is the SINGLE source: the index, the
    drawer, both documents, generate and stage all read it, so they cannot
    disagree about what is on the payout."""
    return payout_carry.sheet(cycle, partner_id, lock=lock)


def _partner_records(cycle, partner_id):
    """The records on one partner's payout for the cycle (the sheet's own
    list): its own-cycle records this payout pays or holds, then the
    policies carried in. REJECTED is already excluded, and so is a record
    another payout pays."""
    return _sheet(cycle, partner_id).records


def _split(records):
    """(payable, held) for a partner's records. Payable = the reconciled /
    calculated computed figures that carry a net payable
    (payout_carry.is_payable - the one test); held = everything else: the
    hold / mismatch / pending exceptions the MIS surfaces but never pays,
    and a payable status with a NULL figure (defensively held)."""
    payable, held = [], []
    for r in records:
        if payout_carry.is_payable(r):
            payable.append(r)
        else:
            held.append(r)
    return payable, held


def _totals(payable, plan=None, adjustments=()):
    """The four batch totals over the payable members, each summed in Python
    from the per-row CONTRIBUTIONS (E7: a 50/50-held record contributes its
    paid-half figures - payout_holds.contribution - everything else its
    stored figures). Under D-1 round-at-END (s55) every figure is quantized
    INDEPENDENTLY from full precision, so gross + GST - TDS can differ from
    net by a paisa per row - the outbound documents surface that delta as an
    explicit rounding_adjustment line (_rounding_adjustment), never silently
    folded into a component. Net is the ANCHOR: it is the sum generate_batch
    persists and the ledger settles, and it is never adjusted.

    ADJ-1 build note 4: `adjustments` are the RELEASED adjustment lines this
    payout prints (adjustment_lines.select_for / applied_on). Each joins the
    foot with its STORED gross / GST / TDS / net (calc_runs.adjustment_figures,
    the blessed back-half) - an adjustment is additional referral fee, so
    its gross is taxable value and its GST, TDS and net are inside the
    document's own, exactly as the adjustment rows at the foot of finance's
    July sheet foot with the policy rows. Nothing is derived here."""
    contribs = [payout_holds.contribution(r, plan) for r in payable]
    contribs += [_adjustment_contribution(e) for e in adjustments]

    def total(key):
        return sum((c[key] for c in contribs if c[key] is not None), ZERO)

    return {'gross': total('gross'), 'gst': total('gst'),
            'tds': total('tds'), 'net': total('net')}


def _recovery_rows(partner_id, cycle, net, batch, open_rows=None):
    """GAP-S5a R2: the recoveries this partner-cycle NETS - the PERSISTED
    APPLIED rows of a generated batch (the fact the documents were frozen
    on), else the live selection over the partner's OPEN recoveries
    (recoveries.select_for: oldest first, whole ones that fit in `net`).
    Same shape as the E7 plan: one derivation backs the projection, the
    documents and generate_batch, so they cannot disagree."""
    if batch is not None and batch.status != models.PayoutBatchStatus.DRAFT:
        return recoveries.applied_on(batch)
    return recoveries.select_for(partner_id, cycle, net, open_rows)


def _recovery_block(rows, net):
    """The R2 block both outbound documents and the drawer print when a
    recovery nets: each cancelled policy and its paid figures, the total
    deducted, and the amount payable after it. None when nothing nets (the
    block is absent, not empty)."""
    if not rows:
        return None
    total = recoveries.recovered_total(rows)
    return {
        'count': len(rows),
        'total': _money(total),
        'net_payable': _money(net),
        'amount_payable': _money(net - total),
        'rows': [{
            'recovery_id': r.pk,
            'policy_no': r.cancellation.policy.policy_no,
            'cancelled_on': r.cancellation.cancelled_on.isoformat(),
            'recovery_cycle': r.recovery_cycle.isoformat(),
            'gross': _money(r.gross_referral),
            'gst': _money(r.gst_amount),
            'tds': _money(r.tds_amount),
            'net': _money(r.net_payable),
        } for r in rows],
        'note': ('Cancelled policies (finance rule, 2026-08-25/26): the '
                 'referral fee paid on each is recovered from the payout of '
                 'the month after the cancellation. Each recovery is '
                 'deducted whole, oldest first, only when it fits within '
                 'the net payable; the amount payable is the net payable '
                 'less these recoveries.'),
    }


def _adjustment_contribution(entry):
    """An adjustment LINE's four figures in the contribution shape
    payout_holds.contribution gives a record - read as stored, never
    derived (ADJ-1 build note 4)."""
    return {'gross': entry.gross_amount, 'gst': entry.gst_amount,
            'tds': entry.tds_amount, 'net': entry.net_payable}


def _adjustment_rows(partner_id, cycle, batch, open_rows=None,
                     applied_rows=None):
    """ADJ-1 build note 4: the released partner adjustments this payout
    PRINTS - the PERSISTED rows of a generated batch (the fact the documents
    were frozen on and the four totals were footed with), else the live
    selection (adjustment_lines.select_for: every released, unprinted entry
    of the partner due on or before the cycle). The recovery-rows shape: one
    derivation backs the projection, the two documents and generate_batch.
    `open_rows` / `applied_rows` are the optional whole-cycle prefetches
    (open_by_partner / applied_by_batch) the index passes so the leg never
    costs a query per row."""
    if batch is not None and batch.status != models.PayoutBatchStatus.DRAFT:
        return adjustment_lines.applied_on(batch, applied_rows)
    return adjustment_lines.select_for(partner_id, cycle, open_rows)


ADJUSTMENT_NOTE = (
    'Partner adjustments (finance, 2026-08-26): an amount owed to the '
    'partner outside any policy row - a reward, a correction - entered by '
    'hand with its reason, approved through the same chain as every '
    'commission figure and released by Finance. Each line is additional '
    'referral fee and is footed with the policy rows: its gross is part of '
    'the taxable value, its GST and TDS are inside the GST and TDS above, '
    'and its net is inside the net payable.')


def _adjustment_block(rows, cycle):
    """The build-note-4 block both outbound documents and the drawer print
    when a released adjustment is on the payout: each entry as ITS OWN line
    (the server's label, its reason, its gross / GST / TDS / net) and the
    four totals the lines add to the foot. None when none prints (the
    block is absent, not empty)."""
    if not rows:
        return None
    t = {k: sum((_adjustment_contribution(e)[k] for e in rows), ZERO)
         for k in ('gross', 'gst', 'tds', 'net')}
    return {
        'count': len(rows),
        'total': _money(t['net']),
        'gross_total': _money(t['gross']),
        'gst_total': _money(t['gst']),
        'tds_total': _money(t['tds']),
        'rows': [{
            'adjustment_id': e.pk,
            'label': adjustment_lines.advice_line_label(e, cycle),
            'kind': e.kind,
            'kind_label': models.AdjustmentKind(e.kind).label,
            'cycle_month': e.cycle_month.isoformat(),
            'cycle_label': _cycle_label(e.cycle_month),
            'linked_policy_no': e.linked_policy_no or None,
            'reason': e.reason,
            'evidence_ref': e.evidence_ref or None,
            'gross': _money(e.gross_amount),
            'gst': _money(e.gst_amount),
            'tds': _money(e.tds_amount),
            'net': _money(e.net_payable),
        } for e in rows],
        'note': ADJUSTMENT_NOTE,
    }


# The MIS row kind of an adjustment line (types.ts MisDocRow.status admits it
# beside the payout display statuses; the modal styles rows by `paid` only).
ADJUSTMENT_ROW_STATUS = 'adjustment'


def _adjustment_mis_row(entry, cycle):
    """One MIS table row for a released adjustment line: the server's label
    where a policy number would be, the kind where the policy type would
    be, and its own gross / GST / TDS / net in the referral columns. No
    premium, no rate - it prices on nothing but the gross finance entered
    (MIS-FORMAT-1 keys)."""
    return {
        'id': 'adjustment-%d' % entry.pk,
        'status': ADJUSTMENT_ROW_STATUS,
        'record_id': None,
        'adjustment_id': entry.pk,
        'paid': True,
        'cells': {
            'segment': 'Adjustment',
            'partner_name': '',
            'customer': entry.linked_policy_no or '',
            'issue_date': '',
            'policy_no': adjustment_lines.advice_line_label(entry, cycle),
            'type_of_policy': 'Partner adjustment - %s'
                              % models.AdjustmentKind(entry.kind).label,
            'plan_type': '', 'plan_name': '', 'vehicle_type': '',
            'company': '', 'gst_status': '',
            'sum_assured': None, 'od': None, 'tp': None,
            'net_premium': None, 'premium_gst': None, 'total_premium': None,
            'rate': None,
            'gross': _money(entry.gross_amount),
            'gst': _money(entry.gst_amount),
            'fee_payable': _money(entry.gross_amount + entry.gst_amount),
            'tds_pct': None,
            'tds': _money(entry.tds_amount),
            'net': _money(entry.net_payable),
        },
        'hold': None,
        'zero': None,
    }


def _hold_plan(cycle, records, payable):
    """The partner's E7 hold plan (payout_holds.derive_holds), derived ONCE
    per payload build so the projection, the documents and the persisted
    batch cannot disagree. Raises ValueError (-> LOUD 400) when the rule
    fires unparameterized or a candidate fails the consistency belt.

    LATE-RELEASE-1: a carried record derives on its OWN cycle
    (payout_carry.hold_plan) - a carried Fresh policy never defeats this
    cycle's hold, and a carried renewal is halved by its own month's rule.
    The builders below hold a sheet and call sheet.hold_plan(); this
    signature stays for a caller that holds only the two lists."""
    return payout_carry.hold_plan(cycle, records, payable)


def _carried_in_block(sheet, plan, rows=False):
    """LATE-RELEASE-1: the policies this payout carries in from an earlier
    cycle, or None when it carries none. `net` is their contribution to this
    payout's net (inside the totals - 'of which', never added again); a
    dash when the hold plan refused. `rows` adds the per-policy list the
    drawer and the documents print; `held_back` names every policy the
    re-list belt refuses to carry here, with the sentence that says why."""
    if sheet is None or not (sheet.carried or sheet.held_back):
        return None
    cycles = []
    for r in sheet.carried:
        c = payout_carry.own_cycle(r)
        if c not in cycles:
            cycles.append(c)
    net = None
    if plan is not None:
        net = sum((payout_holds.contribution(r, plan)['net'] or ZERO
                   for r in sheet.carried), ZERO)
    count = len(sheet.carried)
    block = {
        'count': count,
        'net': _money(net) if sheet.carried else None,
        'from': [_cycle_label(c) for c in cycles],
        'held_back': [{'policy_no': r.policy.policy_no, 'reason': reason}
                      for r, reason in sheet.held_back],
        'note': (
            '%d polic%s carried from %s: released after that month\'s payout '
            'closed, so paid here. Each keeps its own month\'s figures and '
            'rules; the totals above include them.'
            % (count, 'y' if count == 1 else 'ies',
               ' and '.join(_cycle_label(c) for c in cycles))
            if sheet.carried else None),
    }
    if rows:
        block['rows'] = [{
            'record_id': r.id,
            'policy_no': r.policy.policy_no,
            'from_cycle': payout_carry.own_cycle(r).strftime('%Y-%m'),
            'label': payout_carry.carried_label(r),
            'net': (_money(payout_holds.contribution(r, plan)['net'])
                    if plan is not None else None),
        } for r in sheet.carried]
    return block


def _carried_forward_block(sheet, rows=False):
    """LATE-RELEASE-1: the own-cycle policies this payout does NOT pay -
    released after it closed (waiting for the partner's next payout) or
    already on a later one - or None. They are never in this payout's
    totals. `net` is what they will be paid under their own cycle's rules;
    a dash when that plan refuses."""
    if sheet is None or not sheet.left:
        return None
    waiting = [r for r in sheet.left if r.payout_batch_id is None]
    try:
        plan = sheet.left_plan()
    except ValueError:
        plan = None
    net = None
    if plan is not None:
        net = sum((payout_holds.contribution(r, plan)['net'] or ZERO
                   for r in sheet.left), ZERO)
    count = len(sheet.left)
    block = {
        'count': count,
        'waiting': len(waiting),
        'paid_later': count - len(waiting),
        'net': _money(net),
        'note': (
            '%d polic%s became payable after this payout closed and %s not '
            'on it. %s'
            % (count, 'y' if count == 1 else 'ies',
               'is' if count == 1 else 'are',
               ('Waiting for the partner\'s next payout.'
                if len(waiting) == count else
                'Paid with a later payout.' if not waiting else
                '%d waiting for the partner\'s next payout, %d paid with a '
                'later one.' % (len(waiting), count - len(waiting))))),
    }
    if rows:
        twins = payout_carry.relisted_map(waiting)
        block['rows'] = [{
            'record_id': r.id,
            'policy_no': r.policy.policy_no,
            'state': 'waiting' if r.payout_batch_id is None else 'paid_later',
            'net': (_money(payout_holds.contribution(r, plan)['net'])
                    if plan is not None else None),
            'reason': payout_carry.left_reason(r, twins),
        } for r in sheet.left]
    return block


def _rounding_adjustment(t, payable, adjustments=()):
    """ADVICE FOOT (finance decision, Pooja 2026-08-03): the signed paisa
    delta that makes the printed cross-column arithmetic foot -
    net - (gross + GST - TDS) over the payable totals, emitted as an EXPLICIT
    labelled document line so taxable + GST - TDS + adjustment = net. The
    delta is absorbed on its OWN line, never folded into a component (folding
    into GST would desync the advice GST from the MIS GST column; folding
    into gross would desync the per-figure accuracy D-1 bought) and NEVER
    into net (the anchor the batch persists and the ledger settles).

    Returns None when the arithmetic is already clean. LOUD bound: D-1
    independent quantization can drift at most one paisa per payable row, so
    a larger delta is a real arithmetic defect upstream - raise, never
    absorb. Presentation only: no stored figure moves.

    PAY-10 / AUD-P1-004: the refusal NAMES the records. It used to report only
    a delta and a bound, which is the least useful possible sentence at the
    moment it fires - the audit hit it with a single -40,968.41 override and
    the message could not say which of 22 rows carried it. Takes the payable
    RECORDS (not just their count) so it can point at the ones whose own
    columns do not foot.

    ADJ-1 build note 4: the adjustment LINES on the payout count as rows
    too - each is quantized independently by the same back-half, so each
    may carry its own paisa - and are named among the suspects."""
    row_count = len(payable) + len(adjustments)
    delta = t['net'] - (t['gross'] + t['gst'] - t['tds'])
    if delta == ZERO:
        return None
    bound = Decimal('0.01') * row_count
    if abs(delta) > bound:
        raise ValueError(
            'Cross-column drift %s exceeds the one-paisa-per-row rounding '
            'bound (%s over %d payable rows). This is not D-1 rounding '
            'drift but a real arithmetic defect upstream - refusing to '
            'absorb it into a rounding-adjustment line.%s'
            % (delta, bound, row_count, _drift_suspects(payable, adjustments)))
    return delta


# How many offending records a drift refusal names before it stops listing.
DRIFT_SUSPECT_CAP = 10


def _drift_suspects(payable, adjustments=()):
    """The clause a cross-column-drift refusal appends: which records do not
    foot on their OWN columns, and which carry a negative figure. Returns ''
    when nothing individually stands out (the drift is then distributed, which
    is itself worth saying). The adjustment lines (build note 4) are read
    the same way on their own four figures."""
    offenders = []
    for e in adjustments:
        own = [e.gross_amount, e.gst_amount, e.tds_amount, e.net_payable]
        if any(v is None for v in own):
            offenders.append((e, 'a NULL money field'))
            continue
        row_delta = e.net_payable - (e.gross_amount + e.gst_amount
                                     - e.tds_amount)
        if any(v < ZERO for v in own):
            offenders.append((e, 'a NEGATIVE figure (net %s)' % e.net_payable))
        elif abs(row_delta) > Decimal('0.01'):
            offenders.append((e, 'its own columns are off by %s' % row_delta))
    for r in payable:
        own = [r.gross_referral, r.gst_amount, r.tds_amount, r.net_payable]
        if any(v is None for v in own):
            offenders.append((r, 'a NULL money field'))
            continue
        row_delta = r.net_payable - (r.gross_referral + r.gst_amount
                                     - r.tds_amount)
        if any(v < ZERO for v in own):
            offenders.append((r, 'a NEGATIVE figure (net %s)' % r.net_payable))
        elif abs(row_delta) > Decimal('0.01'):
            offenders.append((r, 'its own columns are off by %s' % row_delta))
    if not offenders:
        return (' No single record accounts for it - the drift is spread '
                'across the %d payable rows, so look at the run that '
                'produced them rather than one edit.'
                % (len(payable) + len(adjustments)))
    named = ', '.join(
        ('adjustment %d (%s) - %s'
         % (x.pk, adjustment_lines.advice_line_label(x), why))
        if isinstance(x, models.AdjustmentEntry) else
        ('record %d (policy %s) - %s' % (x.id, x.policy.policy_no, why))
        for x, why in offenders[:DRIFT_SUSPECT_CAP])
    more = ('' if len(offenders) <= DRIFT_SUSPECT_CAP
            else ' and %d more' % (len(offenders) - DRIFT_SUSPECT_CAP))
    return ' The offending record(s): %s%s.' % (named, more)


def _latest_batch(cycle, partner_id):
    """The partner's current batch for the cycle: the highest-run row, or None."""
    return (models.PayoutBatch.objects
            .filter(month=cycle, partner_id=partner_id)
            .order_by('-run_no', '-id')
            .first())

# ---------------------------------------------------------------------------
# The payout-batch LIFECYCLE guard (SPRINT_PAYOUT_GUARDS slice 1)
# ---------------------------------------------------------------------------
# generate_batch used to re-write a batch in ANY state: get_or_create returned
# the existing row, the four totals were overwritten unconditionally, the status
# was reset to GENERATED and _store_generated_document(supersede=True) DELETED
# the frozen bytes of the advice that had actually been sent. Meanwhile the
# ledger validates amount_paid against the net only AT RECORD TIME, so a
# re-footed batch left a recorded payment reading the NEW net against the OLD
# amount - still counted as fully settled, with the shortfall (or, worse, the
# over-payment) invisible.
#
# The rest of the platform already guards this state: stage_batch requires
# GENERATED, and calc_runs SKIPS any record whose payout_batch_id is set
# precisely so money cannot move under a footed batch. Generate was the one
# door in with no guard on it. This closes it.

# The run a generate writes. run_no > 1 (a supplementary "pay the difference"
# run) is expressible in the MODEL but nothing creates one, and what such a run
# should do with money is a FINANCE decision - so this stays a constant and a
# higher run blocks rather than being silently re-footed underneath.
GENERATE_RUN_NO = 1

# Batch states that mean the payout has LEFT THE BUILDING.
_SETTLED_BATCH_STATUSES = (
    models.PayoutBatchStatus.STAGED,
    models.PayoutBatchStatus.SENT,
    models.PayoutBatchStatus.PAID,
)

# Said in every refusal so the operator is not left guessing what to do next.
_SUPPLEMENTARY_NOTE = (
    ' A supplementary run (paying only the difference on a new run number) is '
    'not yet supported - what one should do with money is a finance decision, '
    'not something this guard may assume.')


def settlement_entries(batches):
    """{batch_id: its PaymentLedgerEntry} for `batches`, in ONE query - the
    prefetch a whole-cycle caller hands to batch_acted_on so asking "has
    this money moved?" of every batch does not cost a query per batch
    (LATE-RELEASE-1: the carry asks it of every batch on the sheet)."""
    ids = [b.pk for b in batches if b is not None]
    if not ids:
        return {}
    return {e.batch_id: e for e in
            models.PaymentLedgerEntry.objects.filter(batch_id__in=ids)}


def _ledger_settlement(batch, entries=None):
    """The recorded settlement fact standing against `batch`, as a human
    clause, or None. E5 records these AFTER the batch is footed and never
    re-validates them: a payment's amount is checked against the net only at
    record time, and a TDS challan / GST period is evidence about THIS batch's
    figures. Any of them means money (or a statutory deposit) has already moved
    on the numbers a re-generate would overwrite. `entries` is the optional
    prefetched {batch_id: entry} (settlement_entries)."""
    if entries is not None:
        entry = entries.get(batch.pk)
    else:
        entry = models.PaymentLedgerEntry.objects.filter(batch=batch).first()
    if entry is None:
        return None
    if entry.payment_status in models.LEDGER_PAID_STATUSES:
        return ('a recorded payment of %s (%s, latest reference %r)'
                % (entry.amount_paid,
                   models.LedgerPaymentStatus(entry.payment_status).label,
                   entry.payment_reference))
    if entry.tds_deposit_status == models.TdsDepositStatus.DEPOSITED:
        return ('a TDS deposit recorded against it (challan %r)'
                % entry.tds_challan_ref)
    if entry.gst_deposit_status == models.GstDepositStatus.DEPOSITED:
        return ('a partner GST deposit recorded against it (period %r)'
                % entry.gst_period)
    return None


def regenerate_block(batch):
    """Why `batch` may NOT be (re-)generated, as a LOUD human sentence, or None
    when it may. None for no batch at all (the first generate) and for a DRAFT
    or GENERATED batch nobody has acted on - re-generating an unsent draft is
    legitimate and stays legitimate (a late approval or a released hold changes
    the scope mid-week; that is the ordinary run-week loop).

    THE SINGLE SOURCE: generate_batch raises on it, and can_generate /
    generate_blocked_reason mirror it so the affordance is never offered for an
    action the server refuses."""
    if batch is None:
        return None
    if batch.run_no != GENERATE_RUN_NO:
        return ('Run %d of this partner\'s %s payout already exists. '
                'Re-generating run %d underneath it risks paying the same '
                'money twice.%s'
                % (batch.run_no, _cycle_label(batch.month), GENERATE_RUN_NO,
                   _SUPPLEMENTARY_NOTE))
    acted = batch_acted_on(batch)
    if acted is not None:
        return ('Cannot re-generate: %s. Re-generating would silently re-foot '
                'a figure someone already acted on, DELETE the frozen copy of '
                'the document that was sent, and move the net underneath any '
                'recorded payment - the ledger is never re-validated '
                'afterwards, so the difference would simply disappear.%s'
                % (acted, _SUPPLEMENTARY_NOTE))
    return None


def batch_acted_on(batch, entries=None):
    """What makes `batch` FINAL - the payout has LEFT THE BUILDING (staged /
    sent / paid) or a settlement fact is recorded against it - as a neutral
    human clause naming the evidence, or None when nothing has been acted on.

    THE SINGLE SOURCE for "this money has already moved". Two guards wrap this
    clause in their own consequence sentence and neither redeclares it:
    regenerate_block (slice 1 - a re-generate would re-foot it) and
    approvals.batch_lock_reason (slice 2 - an EDIT / REJECT would change what
    a member is worth underneath it). Deliberately NEUTRAL: the state is one
    fact, the consequence differs per caller."""
    if batch is None:
        return None
    if batch.status in _SETTLED_BATCH_STATUSES:
        return ('payout batch %s is %s - it has already left the building'
                % (batch.pk, models.PayoutBatchStatus(batch.status).label))
    settled = _ledger_settlement(batch, entries)
    if settled is not None:
        return 'payout batch %s carries %s' % (batch.pk, settled)
    return None


# ---------------------------------------------------------------------------
# PAY-1 / AUD-P1-002 - SEQUENCE: reconcile BEFORE you foot, and say so after
# ---------------------------------------------------------------------------
# Nothing sequenced reconciliation before generation. Observed on the real July
# book (audit sandbox, 2026-08-12): batch 16 stored Rs 62,436.51, its FROZEN
# workbook said the same, the ledger recorded PAID Rs 62,436.51 - and after an
# ordinary reconciliation the LIVE document for that partner totalled
# Rs 3,405.92 on 1 paid row. A Rs 59,030.59 gap on one partner, reachable
# without anyone making a mistake, because the stored snapshot and the screen
# re-derive from different moments and neither said so.
#
# Two halves, deliberately different in strength:
#  1. BEFORE - a payable member was never evaluated by any reconciliation
#     run for the cycle. REFUSED at generate, naming the records
#     (per-record since s107 follow-on 8 - a cycle-level check was
#     satisfied by any single run and paid the rest silently).
#     HISTORY OF THE SWITCH: born False (2026-08-13, PAY-1) with the
#     stated trigger "flip it the moment a real insurer MIS file exists" -
#     no such file existed then, so a hard refusal would have blocked
#     every legitimate generate. The files arrived 2026-08-26, and on
#     2026-08-31 the first real reconciliation RAN on both instances
#     (RECONGATE-1, s107 follow-on 12). FLIPPED THE SAME DAY, on the D-20
#     method - measured BEFORE flipping, on the live July book: of 22
#     partners with payable records, 19 generate and 3 refuse (XLNC 15
#     payable / Param Investopedia 3 / Money2me 1 - the partners whose
#     members' insurers sent no readable statement), 0 existing local
#     batches affected, hosted's standing batches untouched by
#     construction (the gate fires at GENERATE only; the stage-time
#     drift belt guards them).
#  2. AFTER - the footed figure and the live figure DISAGREE. That is not a
#     policy question, it is an observable divergence, so it is LOUD on the
#     index, the drawer and the ledger row, and it REFUSES the stage - the
#     step at which a wrong number becomes an outbound document.

REQUIRE_RECONCILED_TO_GENERATE = True


def reconciled_run(cycle):
    """The latest RECONCILED run for `cycle`, or None. UPLOADED (parsed but
    never matched) and FAILED runs do NOT count - a file sitting on the server
    reconciles nothing."""
    return (models.ReconciliationRun.objects
            .filter(cycle_month=cycle,
                    status=models.ReconciliationRunStatus.RECONCILED)
            .order_by('-id').first())


def reconciliation_coverage(cycle):
    """(has_reconciled_run, covered_record_ids) for `cycle`, two queries.
    A record is COVERED when any reconciliation run for THIS cycle
    evaluated it (it has a ReconciliationItem stamped with this
    cycle_month - superseded items count: the record WAS looked at).
    Whole-cycle callers resolve this once and pass it down."""
    covered = set(models.ReconciliationItem.objects.filter(
        cycle_month=cycle).values_list('commission_record_id', flat=True))
    return reconciled_run(cycle) is not None, covered


def unreconciled_note(cycle, records=None, coverage=None):
    """Why footing this now is provisional, as a LOUD human sentence, or
    None when it is genuinely reconciled. Single source: the refusal, the
    index row, the drawer and the audit row all read this.

    PER-RECORD when `records` are given (refuter s107, REAL_DEFECT): with
    per-insurer scoped runs (RECON-1 stage 2) a single RECONCILED run no
    longer means the CYCLE is covered - an insurer that sent no statement
    leaves its records with NO item at all, which is the LEAST-checked
    state, not the most. A cycle-level check was satisfied by any one run
    and would have paid those records without a word. So: with `records`,
    None means every one of them was evaluated by a run for this cycle;
    without, this keeps the cycle-level meaning (any reconciled run) for
    the cycle banner."""
    has_run, covered = (coverage if coverage is not None
                        else reconciliation_coverage(cycle))
    # LATE-RELEASE-1 (rule 4): a carried record belongs to an EARLIER cycle,
    # so this cycle's runs say nothing about it either way. It is covered
    # when a reconciliation run evaluated it at all - which is also the
    # only way it can read 'reconciled' - and a payout that carries
    # policies and has none of its own does not wait on this cycle's run.
    carried = [r for r in (records or [])
               if payout_carry.own_cycle(r) != cycle]
    own = [r for r in (records or [])
           if payout_carry.own_cycle(r) == cycle]
    if not has_run and (own or not carried):
        return (
            'The %s cycle has no RECONCILED insurer-MIS run. Every figure '
            'here is the platform\'s OWN computation, unchecked against what '
            'the insurer says it paid - reconciling afterwards can move a '
            'partner\'s total without moving this document.'
            % _cycle_label(cycle))
    if records is None:
        return None
    uncovered = ([r for r in own if r.id not in covered]
                 + [r for r in carried
                    if not list(r.reconciliations.all())])
    if not uncovered:
        return None
    return (
        '%d of %d record(s) here were never evaluated by any reconciliation '
        'run for %s (e.g. %s) - their insurers\' statements are '
        'unreconciled, so those figures are the platform\'s OWN computation, '
        'unchecked against what the insurer paid.'
        % (len(uncovered), len(records),
           (_cycle_label(cycle) if any(r in own for r in uncovered)
            else 'their own cycle'),
           ', '.join(r.policy.policy_no for r in uncovered[:4])))


def _reconcile_block(payable, unreconciled):
    """The sentence generate REFUSES with when reconciliation is required and
    a payable member was never evaluated by a run for the cycle - or None
    (the switch is off, nothing is payable, or every member is covered).

    LEDGER-UX-1 (s109 follow-on 9): the single source for that refusal.
    generate_batch raises it, and the index row and the drawer withhold
    Generate on it and print it, so no screen offers an action the server
    refuses with a reason nobody saw before the press. `unreconciled` is
    unreconciled_note over the SAME payable records."""
    if not (payable and unreconciled and REQUIRE_RECONCILED_TO_GENERATE):
        return None
    return '%s Reconcile first, then generate.' % unreconciled


def _non_payable_block(partner):
    """The sentence generate REFUSES a non-payable partner with (s91, THE PAY
    POINT), or None. LEDGER-UX-1: one source, so the drawer states the same
    first refusal generate raises instead of a softer one behind it.
    Function-local import: partners imports models only, so this cannot
    invert the layering."""
    from core import partners as _partners
    note = _partners.non_payable_note(partner)
    if note is None:
        return None
    return (
        '%s No payout document is generated for a non-payable partner - '
        'and none is fabricated as a zero either (NO SILENT WRONG '
        'PAYOUT). If this partner SHOULD be paid, reverse the switch '
        'first; that is an audited act, and the refusal is meant to make '
        'you take it deliberately.' % note)


def members_by_batch(cycle):
    """{batch_id: {record_id, ...}} for every batch in `cycle`, in ONE query.
    Whole-cycle callers (the payout index, the ledger index) pass this to
    batch_drift so the staleness check does not cost a query per row."""
    out = {}
    for bid, rid in (models.CommissionRecord.objects
                     .filter(payout_batch__month=cycle)
                     .values_list('payout_batch_id', 'id')):
        out.setdefault(bid, set()).add(rid)
    return out


def batch_drift(batch, payable, plan=None, members=None,
                open_recoveries=None, open_adjustments=None,
                applied_adjustments=None):
    """What has MOVED underneath a footed batch since it was generated, as a
    LOUD human sentence, or None. `payable` / `plan` are the LIVE scope the
    screen re-derives; the batch carries the snapshot it was footed on.

    Compares the member SET and the persisted net - the two things that decide
    what a partner is actually paid. A drifted batch is not corrected here
    (that would re-foot money silently, exactly the slice-1 hazard): it is
    surfaced, and re-generating is the operator's deliberate act.

    `members` is the optional prefetched {batch_id: ids} from
    members_by_batch; without it this reads the batch's own members.
    `open_recoveries` is the optional prefetched list of the partner's OPEN
    recoveries (recoveries.open_by_partner) - GAP-S5a R2: a cancellation
    recorded AFTER the batch was footed leaves a recovery that would fit in
    it and is not in it, which is stale in exactly the way a moved member
    is.

    ADJ-1 build note 4: the batch was footed WITH the adjustment lines it
    printed (the persisted set, `applied_adjustments` prefetched by the
    index), so the live figure re-derives on that same set; a RELEASED entry
    that is NOT on the batch (`open_adjustments`, the partner's unprinted
    ones) is drift while a re-generate can still print it, and the stored
    adjustments total must match the lines linked. A SENT or PAID batch
    cannot be re-footed, so a late release is not held against it - the
    entry CARRIES to the partner's next generated payout instead."""
    if batch is None or batch.status == models.PayoutBatchStatus.DRAFT:
        return None
    if batch.total_net_payable is None:
        return None
    if members is not None:
        stored_ids = members.get(batch.id, set())
    else:
        stored_ids = set(models.CommissionRecord.objects
                         .filter(payout_batch=batch)
                         .values_list('id', flat=True))
    live_ids = {r.id for r in payable}
    printed = adjustment_lines.applied_on(batch, applied_adjustments)
    # D-61: the recovery room is the MEMBERS' net - never widened by a line.
    members_net = _totals(payable, plan)['net'] if payable else ZERO
    live_net = _totals(payable, plan, printed)['net'] if payable else ZERO
    unapplied = recoveries.unapplied_that_fit(batch, members_net,
                                              open_recoveries)
    unprinted = (adjustment_lines.unapplied_for(batch, open_adjustments)
                 if batch.status not in (models.PayoutBatchStatus.SENT,
                                         models.PayoutBatchStatus.PAID)
                 else [])
    stored_adj = adjustment_lines.adjustments_total(printed)
    adj_mismatch = stored_adj != (batch.total_adjustments or ZERO)
    if (stored_ids == live_ids and live_net == batch.total_net_payable
            and not unapplied and not unprinted and not adj_mismatch):
        return None
    parts = []
    if unprinted:
        parts.append('%d released adjustment%s totalling %s (%s) would print '
                     'on it and %s not'
                     % (len(unprinted), '' if len(unprinted) == 1 else 's',
                        _money(adjustment_lines.adjustments_total(unprinted)),
                        ', '.join(adjustment_lines.advice_line_label(
                            e, batch.month) for e in unprinted),
                        'does' if len(unprinted) == 1 else 'do'))
    if adj_mismatch:
        parts.append('its stored adjustments total %s is not the %s of the '
                     'adjustment lines linked to it'
                     % (_money(batch.total_adjustments), _money(stored_adj)))
    if unapplied:
        parts.append('%d open recover%s totalling %s (%s) would net into it '
                     'and %s not'
                     % (len(unapplied),
                        'y' if len(unapplied) == 1 else 'ies',
                        _money(recoveries.recovered_total(unapplied)),
                        ', '.join(r.cancellation.policy.policy_no
                                  for r in unapplied),
                        'is' if len(unapplied) == 1 else 'are'))
    if stored_ids != live_ids:
        gone, joined = stored_ids - live_ids, live_ids - stored_ids
        if gone:
            parts.append('%d policy row(s) it was footed on are no longer '
                         'payable' % len(gone))
        if joined:
            parts.append('%d payable row(s) are not in it' % len(joined))
    if live_net != batch.total_net_payable:
        parts.append('the live total is %s against the %s it was footed on '
                     '(a difference of %s)'
                     % (_money(live_net), _money(batch.total_net_payable),
                        _money(live_net - batch.total_net_payable)))
    return (
        'STALE: this payout batch no longer matches the sheet - %s. The stored '
        'batch, the frozen documents and any ledger row all carry the OLD '
        'figure while every screen re-derives the new one. Re-generate before '
        'staging, sending or paying it.' % '; '.join(parts))


def _latest_batch_for_update(cycle, partner_id):
    """`_latest_batch` with the row LOCKED for the rest of the transaction.
    generate_batch is atomic, so a scan-time-only check would be a check-then-
    act race against stage_batch (calc_runs makes the same guarantee the same
    way). Residual, stated honestly: the PaymentLedgerEntry is a separate row
    and is NOT locked here, so a payment recorded in the same instant as a
    generate is still ordered by the database, not by this lock. A real row
    lock on PostgreSQL; a no-op on SQLite, where writes serialise anyway."""
    return (models.PayoutBatch.objects.select_for_update()
            .filter(month=cycle, partner_id=partner_id)
            .order_by('-run_no', '-id')
            .first())


# ---------------------------------------------------------------------------
# Index (the /invoices screen: KPIs + per-partner rows + facets)
# ---------------------------------------------------------------------------

def _row_status(batch, has_payable):
    if batch is not None:
        if batch.status == models.PayoutBatchStatus.GENERATED:
            return GENERATED
        if batch.status in (models.PayoutBatchStatus.STAGED,
                            models.PayoutBatchStatus.SENT,
                            models.PayoutBatchStatus.PAID):
            return STAGED
        # a DRAFT batch (no documents built yet) reads as not-yet-generated
    return NOT_GENERATED if has_payable else ON_HOLD


def _hold_summary(batch, plan, stored):
    """The E7 renewal-hold rollup a row/drawer shows: the PERSISTED holds of
    a generated batch (the withheld fact), else the live plan's projection.
    (count, held_total) - (0, None) when nothing is held."""
    if batch is not None and batch.status != models.PayoutBatchStatus.DRAFT:
        rows = stored if stored is not None else payout_holds.stored_holds(batch)
        total = sum((h.held_amount for h in rows), ZERO)
        return len(rows), (total if rows else None)
    if plan:
        return len(plan), payout_holds.held_total(plan)
    return 0, None


def _partner_row(partner, payable, held, batch, plan=None, hold_error=None,
                 stored_holds=None, unreconciled=None, members=None,
                 open_recoveries=None, open_adjustments=None,
                 applied_adjustments=None, cycle=None, sheet=None):
    status = _row_status(batch, bool(payable))
    # ADJ-1 build note 4: the released adjustment lines this payout prints
    # (the persisted set of a generated batch, the live selection before).
    # They are INSIDE the four totals; their count and net ride the row as
    # 'of which'.
    adj_rows = _adjustment_rows(partner.id, batch.month if batch else cycle,
                                batch, open_adjustments, applied_adjustments)
    # A generated / staged batch shows its stored snapshot; an ungenerated
    # partner shows the projected payable total (a real computed figure, never
    # fabricated). An on-hold partner has no payable total (null - a dash),
    # and so does a partner whose E7 hold plan REFUSED to derive (the full
    # figure would overstate what the rule allows - never shown as payable).
    if batch is not None and batch.total_net_payable is not None:
        totals = {'gross': batch.total_gross_referral, 'gst': batch.total_gst,
                  'tds': batch.total_tds, 'net': batch.total_net_payable}
        adjusted = batch.total_adjustments
    elif payable and hold_error is None:
        totals = _totals(payable, plan, adj_rows)
        adjusted = adjustment_lines.adjustments_total(adj_rows)
    else:
        totals = {'gross': None, 'gst': None, 'tds': None, 'net': None}
        adjusted = None
    # GAP-S5a R2: what nets against this payout - the batch's persisted
    # figure once generated, the live selection before. None (a dash) when
    # there is no statable net. The room a live selection fits in is the
    # MEMBERS' net (D-61) - an adjustment line never widens it.
    recovered, amount_payable, rec_count = None, None, 0
    if totals['net'] is not None:
        room = (_totals(payable, plan)['net']
                if payable and hold_error is None else ZERO)
        rec_rows = _recovery_rows(partner.id, batch.month if batch else None,
                                  room, batch, open_recoveries)
        if batch is not None and batch.total_net_payable is not None:
            recovered = batch.total_recovered
        else:
            recovered = recoveries.recovered_total(rec_rows)
        rec_count = len(rec_rows)
        amount_payable = totals['net'] - recovered
    held_5050_count, held_5050_total = _hold_summary(batch, plan, stored_holds)
    unsigned_rows = _unapproved(payable)
    approval_block = _approval_block(payable)
    # Slice 1: a batch that has left the building (staged / sent / settled)
    # can never be re-footed, so the row must not advertise what the server
    # refuses. Single source: regenerate_block.
    lifecycle_block = regenerate_block(batch)
    # LEDGER-UX-1: the reconciliation refusal, the one generate raises - only
    # while a generate could still happen. A batch that has left the building
    # is refused on its lifecycle first, and 'Reconcile first, then
    # generate' would be an instruction nobody can follow.
    non_payable = _non_payable_block(partner)
    recon_block = (_reconcile_block(payable, unreconciled)
                   if lifecycle_block is None and non_payable is None
                   else None)
    return {
        'partner_id': partner.id,
        'partner': partner.name,
        'partner_type_label': models.PartnerType(partner.partner_type).label,
        'gst_registered': partner.gst_registered,
        'status': status,
        'status_label': STATUS_LABELS[status],
        'policies': len(payable),
        'held_count': len(held),
        'documents': 2 if batch is not None else 0,
        'gross': _money(totals['gross']),
        'gst': _money(totals['gst']),
        'tds': _money(totals['tds']),
        'net_payable': _money(totals['net']),
        # GAP-S5a R2: recoveries netted (or that would net) and what is
        # actually paid after them. amount_payable == net_payable when none.
        'recovered': _money(recovered),
        'recoveries_count': rec_count,
        # ADJ-1 build note 4: the released adjustment lines printed (or
        # that would print) on this payout and their net - INSIDE the
        # totals above ('of which'), never added to amount_payable.
        'adjustments_total': _money(adjusted),
        'adjustments_count': len(adj_rows) if totals['net'] is not None else 0,
        'amount_payable': _money(amount_payable),
        'run_no': batch.run_no if batch is not None else None,
        'batch_id': batch.id if batch is not None else None,
        'can_generate': (bool(payable) and hold_error is None
                         and approval_block is None
                         and lifecycle_block is None
                         and recon_block is None
                         and non_payable is None),
        # E7: the 50/50 renewal-hold rollup (LOUD, never folded away).
        'held_5050_count': held_5050_count,
        'held_5050_total': _money(held_5050_total),
        'hold_blocked_reason': hold_error or approval_block,
        # Slice 1: why a re-generate is refused. DELIBERATELY a separate key
        # from hold_blocked_reason - that one is the E7 50/50 refusal and the
        # row captions the two differently (a shared key would print the wrong
        # caption for whichever reason arrived).
        'generate_blocked_reason': lifecycle_block,
        # s71: how many payable members have not completed the chain. The row
        # shows it; while REQUIRE_APPROVAL_TO_GENERATE is False it does NOT
        # change can_generate (warn + record - Tanish's 2026-08-08 decision).
        'unapproved_count': len(unsigned_rows),
        'unapproved': bool(unsigned_rows),
        # PAY-1: the two sequence signals. `drift_reason` is the observed
        # divergence (the footed figure no longer matches the sheet) and is
        # the one that blocks staging; `unreconciled_reason` is the weaker
        # "nothing has checked this against the insurer yet".
        'drift_reason': batch_drift(batch, payable, plan, members=members,
                                    open_recoveries=open_recoveries,
                                    open_adjustments=open_adjustments,
                                    applied_adjustments=applied_adjustments),
        'unreconciled_reason': unreconciled,
        # LEDGER-UX-1: why Generate is withheld for an unreconciled member -
        # its own key, because the row captions it differently from the
        # lifecycle lock and the hold-plan refusal.
        'reconcile_blocked_reason': recon_block,
        # PAY-7 / AUD-P6-001: generate_batch REFUSES a non-payable partner
        # (s91) - the row must say so before someone clicks it, not after.
        'is_payable': partner.is_payable,
        'non_payable_reason': partner.non_payable_reason or None,
        # LATE-RELEASE-1: of the policies above, the ones carried in from an
        # earlier cycle (inside the totals), and the own-cycle policies this
        # payout does not pay because they were released after it closed.
        'carried_in': _carried_in_block(sheet,
                                        plan if hold_error is None else None),
        'carried_forward': _carried_forward_block(sheet),
    }


def build_index(cycle):
    """The /invoices screen payload for `cycle` (a first-of-month date): the KPI
    row (ready-to-send / on-hold / not-yet-generated + staged), one row per
    partner that has records on the cycle's sheet - or policies carried in
    from an earlier cycle (LATE-RELEASE-1: a partner with nothing new this
    month still gets a row when a late-released policy is waiting to be paid
    here) - and the list-filter counts."""
    sheets = payout_carry.sheets(cycle)

    # E7: one query for every batch's persisted HELD rows (avoids a per-row
    # lookup; the projection for ungenerated partners uses the live plan).
    holds_by_batch = {}
    for h in (models.CommissionHold.objects
              .filter(batch__month=cycle, status=models.HoldStatus.HELD)):
        holds_by_batch.setdefault(h.batch_id, []).append(h)

    # PAY-1: resolved ONCE per index build (two queries), then applied
    # per-row - the per-record half of unreconciled_note (refuter s107)
    # means two partners in one cycle can honestly differ.
    coverage = reconciliation_coverage(cycle)
    unreconciled = unreconciled_note(cycle, coverage=coverage)
    members = members_by_batch(cycle)
    # GAP-S5a R2: every partner's OPEN recoveries due by this cycle, in one
    # query (the projection + the drift leg read from it per row).
    open_recs = recoveries.open_by_partner(cycle)
    # ADJ-1 build note 4: every partner's RELEASED, unprinted adjustments
    # due by this cycle, and every batch's printed lines - two queries for
    # the whole index (the projection, the foot and the drift leg read
    # from them per row).
    open_adjs = adjustment_lines.open_by_partner(cycle)
    applied_adjs = adjustment_lines.applied_by_batch(cycle)

    rows = []
    for sheet in sheets.values():
        partner = sheet.partner
        payable, held = sheet.payable, sheet.held
        row_unreconciled = unreconciled_note(cycle, records=payable,
                                             coverage=coverage)
        # A refused hold plan (rule fires unparameterized / a record failed
        # the consistency belt) must not 500 the whole index: the partner's
        # row renders with dash totals + the LOUD reason instead.
        plan, hold_error = None, None
        try:
            plan = sheet.hold_plan()
        except ValueError as exc:
            hold_error = str(exc)
        batch = sheet.batch
        rows.append(_partner_row(
            partner, payable, held, batch, plan=plan, hold_error=hold_error,
            stored_holds=holds_by_batch.get(batch.id if batch else None, []),
            unreconciled=row_unreconciled, members=members,
            open_recoveries=open_recs.get(partner.id, []),
            open_adjustments=open_adjs.get(partner.id, []),
            applied_adjustments=applied_adjs, cycle=cycle, sheet=sheet))
    rows.sort(key=lambda x: x['partner'])

    def _count(pred):
        return sum(1 for x in rows if pred(x))

    kpis = {
        'ready_to_send': _count(lambda x: x['status'] == GENERATED),
        'staged': _count(lambda x: x['status'] == STAGED),
        'on_hold': _count(lambda x: x['status'] == ON_HOLD),
        'not_generated': _count(lambda x: x['status'] == NOT_GENERATED),
        'partners_total': len(rows),
        # PAY-1: how many footed batches no longer match the sheet. A KPI
        # rather than a per-row detail because ONE stale batch is a
        # cycle-level stop, not a row-level nit.
        'stale': _count(lambda x: x['drift_reason'] is not None),
    }
    counts = {
        FILTER_ALL: len(rows),
        FILTER_READY: _count(lambda x: x['status'] in (GENERATED, STAGED)),
        FILTER_HOLD: kpis['on_hold'],
    }
    return {
        'cycle': cycle.strftime('%Y-%m'),
        'cycle_label': _cycle_label(cycle),
        'kpis': kpis,
        'counts': counts,
        'rows': rows,
        # PAY-1: cycle-level, so the banner does not have to be inferred from
        # 72 identical row values.
        'unreconciled_reason': unreconciled,
        'can_generate': None,   # filled per-request by the view (role-aware)
    }


# ---------------------------------------------------------------------------
# Batch detail (the drawer)
# ---------------------------------------------------------------------------

def _held_rows(held):
    """The held-excluded list for the drawer: each held policy with its real
    reason (never invented). These are surfaced, never paid."""
    return [{
        'policy_no': r.policy.policy_no,
        'product': models.ProductLine(r.policy.product).label,
        'reason': dashboard._attention_reason(r) or '(no reason recorded)',
    } for r in held]


def _blocked_reason(held):
    """Why an on-hold partner cannot generate: the distinct held reasons, so the
    drawer explains it (slab / motor basis unresolved) rather than a bare 'no'."""
    reasons = []
    for h in held:
        reason = dashboard._attention_reason(h)
        if reason and reason not in reasons:
            reasons.append(reason)
    if not reasons:
        return ('No payable policy for this partner this cycle - nothing to '
                'generate.')
    return ('No payable policy yet: %s. A held policy is never paid on an '
            'estimate.' % '; '.join(reasons))


def _nothing_payable_reason(sheet):
    """Why a partner with nothing payable on this payout cannot generate.
    LATE-RELEASE-1: a policy the re-list belt holds back is named FIRST -
    it is the one fact here somebody can act on - then the held reasons."""
    if sheet.held_back:
        return ' '.join(reason for _r, reason in sheet.held_back)
    return _blocked_reason(sheet.held)


def build_detail(cycle, partner_id, user=None):
    """One partner's batch detail for the drawer: the summary + net card, the
    documents list, the held-excluded note, the delivery block and the
    role-aware action availability. `user` gates the generate / stage actions
    (the server re-enforces on the write endpoints)."""
    partner = models.Partner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise KeyError(partner_id)
    sheet = _sheet(cycle, partner_id)
    payable, held = sheet.payable, sheet.held
    batch = _latest_batch(cycle, partner_id)
    status = _row_status(batch, bool(payable))

    # E7: derive the hold plan; a refusal renders LOUDLY (dash totals + the
    # reason) instead of overstating the payable figure or 500ing.
    plan, hold_error = None, None
    try:
        plan = sheet.hold_plan()
    except ValueError as exc:
        hold_error = str(exc)

    # ADJ-1 build note 4: the released adjustment lines this payout prints
    # (the persisted set of a generated batch, the live selection before);
    # they foot WITH the members into the four totals.
    adj_rows = _adjustment_rows(partner_id, cycle, batch)
    if batch is not None and batch.total_net_payable is not None:
        totals = {'gross': batch.total_gross_referral, 'gst': batch.total_gst,
                  'tds': batch.total_tds, 'net': batch.total_net_payable}
        adjusted = batch.total_adjustments
    elif payable and hold_error is None:
        totals = _totals(payable, plan, adj_rows)
        adjusted = adjustment_lines.adjustments_total(adj_rows)
    else:
        # No payable policy (on-hold) or a refused hold plan: every figure
        # is a dash, never a 0.00 and never an overstated full figure
        # (NO SILENT WRONG PAYOUT).
        totals = {'gross': None, 'gst': None, 'tds': None, 'net': None}
        adjusted = None

    # GAP-S5a R2: the recoveries this payout nets (persisted for a generated
    # batch, the live selection before) and the amount payable after them.
    # The room is the MEMBERS' net (D-61), never widened by a line.
    rec_rows, recovered, amount_payable = [], None, None
    if totals['net'] is not None and payable and hold_error is None:
        rec_rows = _recovery_rows(partner_id, cycle,
                                  _totals(payable, plan)['net'], batch)
        recovered = (batch.total_recovered
                     if batch is not None and batch.total_net_payable is not None
                     else recoveries.recovered_total(rec_rows))
        amount_payable = totals['net'] - recovered
    held_5050_count, held_5050_total = _hold_summary(batch, plan, None)
    # Slice 1: the payout-batch lifecycle guard. It OUTRANKS every other
    # blocked reason below - the money has already been acted on, which is a
    # harder stop than an unresolved hold or a missing signature.
    lifecycle_block = regenerate_block(batch)
    # PAY-1: has the sheet moved underneath the footed batch?
    drift = batch_drift(batch, payable, plan if hold_error is None else None)
    # PAY-12: the two things that stop a built package being marked ready to
    # send. Drift FIRST - a stale figure is a harder stop than a missing
    # signature, and reporting the softer one would send the reader after the
    # wrong fix.
    # s107 follow-on 45: third stop, after the two above - an unconfirmed
    # zero on the package (the softest stop: the figures are right, the
    # confirmation is what is missing).
    stage_block = (drift or _stage_approval_block(payable)
                   or _zero_stage_block(payable,
                                        plan if hold_error is None else None))
    has_docs = batch is not None
    may_generate = can_generate_invoices(user)
    # LEDGER-UX-1: per-record over the payable members, computed once - the
    # drawer's warning and the refusal generate raises read the same note.
    unreconciled = unreconciled_note(cycle, records=payable)
    non_payable = _non_payable_block(partner)
    recon_block = (_reconcile_block(payable, unreconciled)
                   if lifecycle_block is None and non_payable is None
                   else None)
    # LEDGER-UX-2 item 1: the generate-time drift refusals, derived with
    # the SAME helper generate_batch raises them from - so Generate is
    # WITHHELD with the sentence the press would have returned, never
    # offered and then refused.
    money_drift = (generate_drift_block(cycle, partner, payable, adj_rows)
                   if payable and lifecycle_block is None
                   and non_payable is None else None)
    documents = [
        {'kind': 'mis', 'label': 'Partner Payout MIS',
         'available': has_docs or bool(payable)},
        {'kind': 'invoice', 'label': INSTRUMENT_LABEL,
         'available': has_docs or bool(payable)},
    ]
    return {
        'cycle': cycle.strftime('%Y-%m'),
        'cycle_label': _cycle_label(cycle),
        'partner': {
            'id': partner.id,
            'name': partner.name,
            'partner_code': partner.partner_code,
            'partner_type_label': models.PartnerType(partner.partner_type).label,
            'gst_registered': partner.gst_registered,
            # AUD-B7-002. The drawer is a DIAGNOSTIC surface, so it does not
            # refuse - it shows the basis the money used AND the drift, so a
            # human can see what generate will refuse and why.
            'tds_basis_label': _tds_basis_label(partner, payable),
            'tds_basis_current': models.TdsBasis(partner.tds_basis).label,
            'tds_basis_drift': tds_basis_drift(partner, payable),
            # PAY-7: the drawer says it too, with the reason.
            'is_payable': partner.is_payable,
            'non_payable_reason': partner.non_payable_reason or None,
        },
        'status': status,
        'status_label': STATUS_LABELS[status],
        'net': {
            'gross': _money(totals['gross']),
            'gst': _money(totals['gst']),
            'tds': _money(totals['tds']),
            'net_payable': (_money(totals['net'])
                            if payable and hold_error is None else None),
            # GAP-S5a R2: the deduction and what is paid after it.
            'recovered': _money(recovered),
            'amount_payable': _money(amount_payable),
            # ADJ-1 build note 4: of which released adjustments (inside
            # the four figures above, never added again).
            'adjustments': _money(adjusted),
        },
        # GAP-S5a R2: the recoveries block (absent when nothing nets).
        'recoveries': _recovery_block(rec_rows, totals['net']),
        # ADJ-1 build note 4: the adjustment lines block (absent when none
        # prints) - each released entry as its own line.
        'adjustments': _adjustment_block(adj_rows, cycle),
        'policies': len(payable),
        'held': _held_rows(held),
        # LATE-RELEASE-1: the policies carried in from an earlier cycle
        # (inside the figures above, each NAMED with the month it came
        # from), and the own-cycle policies this payout does not pay -
        # released after it closed. Both absent when there are none.
        'carried_in': _carried_in_block(
            sheet, plan if hold_error is None else None, rows=True),
        'carried_forward': _carried_forward_block(sheet, rows=True),
        # E7: the 50/50 renewal-hold rollup (persisted rows for a generated
        # batch, the live plan's projection otherwise).
        'renewal_hold': ({
            'count': held_5050_count,
            'held_total': _money(held_5050_total),
        } if held_5050_count else None),
        # s71: the unsigned members, NAMED. None when everything is signed.
        'unapproved': _unapproved_block(payable),
        'documents': documents,
        'delivery': {
            'recipient_emails': list(partner.emails or []),
            'recipient_hint': partner.name,
            'dispatched': False,   # seam (b): STAGED only, never sent
        },
        'batch_id': batch.id if batch is not None else None,
        'run_no': batch.run_no if batch is not None else None,
        # SIGNED-INVOICE-1: the stored signed copy (None until uploaded) and
        # whether THIS user may attach one (role + a generated batch).
        'signed_invoice': signed_invoice_info(cycle, partner_id),
        'can_upload_signed': (can_upload_signed_invoice(user)
                              and batch is not None
                              and batch.status in _DOCS_BUILT_STATUSES),
        'can_generate': (may_generate and bool(payable) and hold_error is None
                         and _approval_block(payable) is None
                         and lifecycle_block is None
                         and recon_block is None
                         and money_drift is None
                         and non_payable is None),
        # PAY-1: the drift is an observed divergence, so it BLOCKS the stage -
        # the step at which a stale figure becomes an outbound document. The
        # server refuses it in stage_batch; this only stops the UI offering
        # an action the server would refuse.
        'can_stage': (may_generate and batch is not None
                      and batch.status == models.PayoutBatchStatus.GENERATED
                      and stage_block is None),
        'drift_reason': drift,
        # Per-record over the payable members (refuter s107): the drawer
        # must say when THIS partner's money is the unchecked kind, not
        # whether some other insurer's run happens to exist.
        'unreconciled_reason': unreconciled,
        'stage_blocked_reason': stage_block,
        # Slice 5: the way back out of staging (STAGED -> GENERATED), which is
        # what makes the slice-1/2 refusals a guard rather than a trap. Offered
        # only where withdraw_batch would actually succeed.
        'can_withdraw': (may_generate and batch is not None
                         and batch.status == models.PayoutBatchStatus.STAGED
                         and withdraw_block(batch) is None),
        'withdraw_blocked_reason': withdraw_block(batch),
        # LEDGER-UX-1: the refusals in generate_batch's own order - the
        # partner's payability, the lifecycle, then (with something payable)
        # the approval, the reconciliation and the hold plan - so the drawer
        # never shows a softer stop in front of a harder one.
        'generate_blocked_reason': (
            non_payable if non_payable is not None
            else lifecycle_block if lifecycle_block is not None
            else (money_drift or _approval_block(payable) or recon_block
                  or hold_error)
            if payable
            else hold_error if hold_error is not None
            else _nothing_payable_reason(sheet)),
    }


# ---------------------------------------------------------------------------
# The two outbound documents (the only NEW pieces - no in-app equivalent)
# ---------------------------------------------------------------------------

def _brand(cycle):
    """The document brand block. PAY-4 / AUD-P3-002 + AUD-P3-005: `company` is
    the CONFIGURED legal entity (D-14: SHRIGODA INSURANCE BROKERS LIMITED),
    resolved per cycle like every other document field - never the hardcoded
    'BeyondSure' that printed on the audit's real stored workbooks.

    Concord is the PLATFORM (its mark stays in-app); a partner-facing document
    carries the paying entity's legal name. The real logo + font are still ON
    HOLD (a build-time drop-in per Tanish), so a TEXT wordmark stands in."""
    name = document_config.entity_name(cycle)
    return {
        'company': name or document_config.ENTITY_NOT_ON_RECORD,
        'company_on_record': name is not None,
        'wordmark_placeholder': True,
    }

MIS_FOOTNOTE = ('Motor policies are paid on the OD premium or the net premium '
                'per the finance-approved OD/TP basis matrix (item 1.3); the '
                'OD and TP columns carry each motor policy\'s own premium '
                'split.')


MIS_NOTE = ('Paid-out policies only. Net payable = gross referral + GST - TDS, '
            'summed to the paise. A held or mismatched policy shows an em-dash '
            'and is excluded from the total - never paid on an estimate.')


# --- PAY-3 / AUD-P3-003: a zero on a partner document says so -------------
# The audit generated and STORED a Rs 0.00 payout advice + MIS for a real
# partner on Rs 94,409 of premium, with no marker on either document. The row
# looked exactly like a row that had paid properly. calc_runs now holds an
# UNEXPLAINED zero before it can reach a document at all; these blocks cover
# what legitimately still can - the engine's explicit code-change NIL, and any
# record computed before that rule existed.
#
# The wording is PARTNER-FACING on purpose: it states the fact and its status,
# never our grid-cell ids (the internal provenance stays on the record, the
# sweep report and the hold reason, where the person triaging it works).

def _zero_marker(record, contribution):
    """The zero note for ONE document row, or None when the row pays money.
    Reads the row's ACTUAL contribution, so a 50/50-held row that pays a real
    half is not called a zero.

    s107 follow-on 45 - ONE verdict for the document AND the stage gate
    (_zero_stage_block reads this; the second refuter round found the two
    disagreeing): a row is EXPLAINED when its own figures pay but this
    cycle's contribution is nil under the renewal hold rule (a 100% hold),
    when the stored provenance says the zero is by rule (zero_sweep's one
    reading, through explained_for for a zero-PREMIUM record the sweep does
    not count), or when finance CONFIRMED the nil - on the policy
    (policy_facts) or with the ZERO-CONFIRMED token on its approval row."""
    net = contribution['net'] if contribution else None
    if net is None or net != ZERO:
        return None
    if record.net_payable is not None and record.net_payable != ZERO:
        # The row pays; only this cycle's contribution is nil - the E7
        # renewal hold withheld all of it. Explained by that rule, released
        # on its terms; not a zero payout and never 'under review'.
        return {
            'explained': True, 'confirmed': False, 'kind': 'withheld',
            'label': 'Nil this cycle - withheld',
            'note': ('This policy\'s referral is withheld in full this cycle '
                     'under the health renewal rule and is released on that '
                     'rule\'s own terms - nothing is lost.'),
        }
    flag = zero_sweep.flag_for(record)
    if flag is not None:
        explained = bool(flag['explained'])
    else:
        explained = bool(zero_sweep.explained_for(record)[0])
    confirmed = (not explained
                 and (policy_facts.zero_confirmed(record.policy)
                      or _zero_confirmed(record)))
    if explained:
        label, note = ('Nil by rule',
                       'No referral fee arises on this policy under the '
                       'agreed rules for its transaction type.')
    elif confirmed:
        label, note = ('Nil - confirmed by finance',
                       'Nothing is payable on this policy; finance has '
                       'confirmed it, and the confirmation is on record.')
    else:
        label, note = ('Nil - under review',
                       'Nothing is payable on this policy and the reason is '
                       'still being confirmed with finance - this row is NOT '
                       'final.')
    return {'explained': explained or confirmed, 'confirmed': confirmed,
            'kind': 'zero', 'label': label, 'note': note}


def _zero_block(payable, plan, totals):
    """The document-level zero block, or None when the document pays money.
    Two distinct facts, because they are different conversations: SOME rows
    pay nothing, and the WHOLE document pays nothing."""
    markers = [(r, _zero_marker(r, payout_holds.contribution(r, plan)))
               for r in payable]
    zeros = [r for r, m in markers if m is not None]
    unexplained = [r for r, m in markers if m is not None and not m['explained']]
    whole = bool(payable) and totals['net'] == ZERO
    if not zeros and not whole:
        return None
    return {
        'rows': len(zeros),
        'unexplained_rows': len(unexplained),
        'whole_document': whole,
        'note': (
            'This advice totals ZERO. It is issued so the cycle is on record, '
            'not because a payment is due - every policy on it pays nothing '
            'and is under review. Do not treat it as a final settlement.'
            if whole else
            '%d of the %d policies on this document pay nothing.%s'
            % (len(zeros), len(payable),
               (' %d of those are still being confirmed with finance and are '
                'NOT final.' % len(unexplained)) if unexplained else
               ' Each is a nil by rule.')),
    }


def _zero_confirmed(record):
    """True when an APPROVE on this record's policy carried the
    ZERO-CONFIRMED token - the PAY-3 belt's own semantics, unchanged: an
    approver typed it, verbatim, on the record's approval row and the audit
    trail (any step; the belt does not gate the token by role)."""
    from core import approvals   # lazy: approvals sits above invoices
    return models.Approval.objects.filter(
        policy_id=record.policy_id,
        decision=models.ApprovalDecision.APPROVE,
        comment__icontains=approvals.ZERO_ACK_TOKEN).exists()


def _zero_stage_block(payable, plan):
    """Why staging is refused when a payable member pays NOTHING for no
    recorded reason - or None (every zero on the package is a nil BY RULE,
    or finance confirmed it with the token).

    AUD-P3-006 / AUD-B4-001 (s107 follow-on 45): the document printed the
    zero verdict since PAY-3, the run holds an unexplained zero and an
    APPROVE on one needs the token - but a package whose zero predates
    those belts (never re-run) generated and STAGED with only the printed
    marker. Staging marks a package ready to send and dispatches nothing,
    so it is the last point at which an unconfirmed nil is still ours.
    Refused, NAMING the policies; generate stays open (ops has to SEE the
    marked package to chase the confirmation).

    THE WAY OUT (FM-13). This block only ever fires on a package whose
    members are all APPROVED (the signature gate reports first), and an
    APPROVED record can take no further approval decision and is skipped
    by the run - so the two routes the belts offer a CALCULATED record
    (record the rule and recompute; approve with the ZERO-CONFIRMED token)
    do not exist from here. The route that does: finance records the nil
    ON THE POLICY through the confirmation act
    (scripts/confirm_policy_fact.py, policy_facts.ZERO_CONFIRMED) - audited,
    the actor named - and the package stages. A ZERO-CONFIRMED token an
    approver typed on the record's own approval row counts too (the PAY-3
    belt's semantics, unchanged). The verdict is _zero_marker's - the same
    one the documents print - so the gate and the printed row cannot
    disagree."""
    from core import approvals   # lazy, as above
    rows = []
    for r in payable:
        marker = _zero_marker(r, payout_holds.contribution(r, plan))
        if marker is None or marker['explained']:
            continue
        rows.append(r)
    if not rows:
        return None
    return (
        'NOT READY TO SEND: %d of %d payable policies pay NOTHING and no rule '
        'or finance confirmation explains it (%s). A document carrying an '
        'unconfirmed zero must not be marked ready to send - the row reads as '
        'a completed nil. The way out: finance records the nil on the policy '
        'by the confirmation act (scripts/confirm_policy_fact.py, %s) - or, '
        'for a record still CALCULATED, a rule that makes it a nil (then '
        'recompute) or an APPROVE carrying the %s token; then stage.'
        % (len(rows), len(payable),
           ', '.join(r.policy.policy_no for r in rows),
           policy_facts.ZERO_CONFIRMED, approvals.ZERO_ACK_TOKEN))


def _renewal_hold_block(plan, payable):
    """The E7 50/50 block both outbound documents print when the rule fired:
    the withheld gross + its provenance, LOUD and self-explaining. None when
    nothing is held (the block is absent, not empty)."""
    if not plan:
        return None
    pct = next(iter(plan.values())).hold_pct
    return {
        'count': len(plan),
        'pct': _money(pct),
        'held_total': _money(payout_holds.held_total(plan)),
        'full_gross': _money(_sum(payable, 'gross_referral')),
        'note': ('Renewal-only health business: %s%% of the gross referral '
                 'fee on each health renewal is withheld this cycle (the '
                 'finance 50/50 rule, confirmed 2026-08-05). GST and TDS '
                 'are computed on the paid half; the held half carries its '
                 'own GST and TDS when a qualifying fresh policy releases '
                 'it.' % pct),
    }


def partner_mis_document(cycle, partner_id):
    """The Partner Payout MIS document payload, in the CLIENT'S OWN format
    (MIS-FORMAT-1: Pooja's 2026-09-16 'Partner MIS format' mail - her Abchlor
    reimbursement book's 24 columns, labels verbatim). One row per the
    partner's cycle policies. Policy FACTS (premiums, plan, vehicle) print on
    every row, held included; COMPUTED referral figures print on payable rows
    and an em-dash on held rows, and held stays excluded from the referral
    totals. Totals sum per-row Decimals in Python."""
    partner = models.Partner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise KeyError(partner_id)
    sheet = _sheet(cycle, partner_id)
    payable, held = sheet.payable, sheet.held
    # E7: a refused plan raises here -> the document views' LOUD 400 (a
    # partner-facing document never renders figures the rule forbids).
    plan = sheet.hold_plan()
    batch = _latest_batch(cycle, partner_id)
    # ADJ-1 build note 4: the released adjustment lines this payout prints
    # - rows of their own under the policy rows, footed into the totals.
    adj_rows = _adjustment_rows(partner_id, cycle, batch) if payable else []

    # MIS-FORMAT-1 (Pooja's 2026-09-16 mail, Tanish's go 2026-09-21): the
    # columns and labels are the CLIENT'S OWN reimbursement-MIS format,
    # VERBATIM from her Abchlor July book (correspondence/2026-09-16-
    # partner-mis-format-RECEIVED.md) - her spellings included, so finance
    # recognises their own headers. policy_fact=True marks a FACT OF THE
    # POLICY (prints on held rows too); a computed referral column keeps the
    # em-dash / HOLD-marker rule on held rows. Supersedes the 11-column A1b
    # layout and MOTOR-MIS-1's Calc base/Base pair on THIS document: the OD
    # and TP columns now carry the premium split, the footnote names the
    # basis matrix, and the approvals drawer keeps the full provenance chain.
    columns = [
        {'key': 'segment', 'label': 'Segment',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'partner_name', 'label': 'Partner Name.',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'customer', 'label': 'Customer Name',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'issue_date', 'label': 'Policy Issue Date',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'policy_no', 'label': 'Policy No.',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'type_of_policy', 'label': 'Type Of Policy',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'plan_type', 'label': 'Plan Type',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'plan_name', 'label': 'Plan Name',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'vehicle_type', 'label': 'Vehicle Type',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'company', 'label': 'Company Name',
         'kind': TEXT, 'align': 'left', 'policy_fact': True},
        {'key': 'sum_assured', 'label': 'Sum Assured',
         'kind': MONEY, 'align': 'right', 'policy_fact': True},
        {'key': 'od', 'label': 'OD',
         'kind': MONEY, 'align': 'right', 'policy_fact': True},
        {'key': 'tp', 'label': 'TP',
         'kind': MONEY, 'align': 'right', 'policy_fact': True},
        {'key': 'net_premium', 'label': 'Net Premium Paid',
         'kind': MONEY, 'align': 'right', 'policy_fact': True},
        {'key': 'premium_gst', 'label': 'GST',
         'kind': MONEY, 'align': 'right', 'policy_fact': True},
        {'key': 'total_premium', 'label': 'Final Total Premium',
         'kind': MONEY, 'align': 'right', 'policy_fact': True},
        {'key': 'gst_status', 'label': 'GST Non GST Status',
         'kind': TEXT, 'align': 'center', 'policy_fact': True},
        {'key': 'rate', 'label': 'Referal rates.',
         'kind': PERCENT, 'align': 'right'},
        {'key': 'gross', 'label': 'Gross Referral fee.',
         'kind': MONEY, 'align': 'right'},
        {'key': 'gst', 'label': 'GST.',
         'kind': MONEY, 'align': 'right'},
        {'key': 'fee_payable', 'label': 'Referral fee Payable.',
         'kind': MONEY, 'align': 'right'},
        {'key': 'tds_pct', 'label': 'TDS %.',
         'kind': PERCENT, 'align': 'right'},
        {'key': 'tds', 'label': 'TDS.',
         'kind': MONEY, 'align': 'right'},
        {'key': 'net', 'label': 'NET PAYABLE (INCL- OF GST).',
         'kind': MONEY, 'align': 'right'},
    ]

    def _fact(value):
        # A captured policy figure prints; an uncaptured one stays blank -
        # never invented, never coerced to 0.
        return None if value is None else _money(value)

    def _cells(r, paid):
        p = r.policy
        attrs = p.product_attributes or {}
        prem_gst = p.gst_amount
        # E7: a 50/50-held row prints the PAID-HALF figures (the money this
        # cycle actually pays; GST/TDS are computed on the paid half - Q3).
        # The held gross rides the row's hold marker, never a money cell.
        c = payout_holds.contribution(r, plan) if paid else None
        return {
            'segment': p.segment or models.ProductLine(p.product).label,
            'partner_name': partner.name,
            'customer': p.customer_name or '',
            'issue_date': (p.issue_date.strftime('%d-%m-%Y')
                           if p.issue_date else ''),
            'policy_no': p.policy_no,
            'type_of_policy': str(attrs.get('type_of_policy') or ''),
            'plan_type': p.plan_type or '',
            'plan_name': str(attrs.get('plan_name') or ''),
            'vehicle_type': p.vehicle_type or '',
            'company': p.insurer,
            'sum_assured': _fact(p.sum_insured),
            'od': _fact(p.od_amount),
            'tp': _fact(p.tp_amount),
            'net_premium': _money(p.net_premium),
            'premium_gst': _fact(prem_gst),
            # Her book's own arithmetic: Final Total Premium = net + GST,
            # a blank GST footing as 0 (health rows print total = net).
            'total_premium': _money(p.net_premium + (prem_gst or ZERO)),
            # Derived from the captured premium GST; unknown stays blank
            # (her status column is a source classification we do not hold).
            'gst_status': ('' if prem_gst is None else
                           'GST' if prem_gst > ZERO else 'Non GST'),
            'rate': _money(r.rate_used) if paid else None,
            'gross': _money(c['gross']) if paid else None,
            'gst': _money(c['gst']) if paid else None,
            'fee_payable': (_money(c['gross'] + c['gst'])
                            if paid else None),
            'tds_pct': _money(r.tds_pct) if paid else None,
            'tds': _money(c['tds']) if paid else None,
            'net': _money(c['net']) if paid else None,
        }

    def _row_hold(r):
        split = plan.get(r.id) if plan else None
        if split is None:
            return None
        return {'held_amount': _money(split.held_gross),
                'hold_pct': _money(split.hold_pct)}

    def _row_carried(r):
        # LATE-RELEASE-1: a row paid here for an EARLIER cycle says so on
        # the row - it is otherwise indistinguishable from this month's.
        own = payout_carry.own_cycle(r)
        if own == cycle:
            return None
        return {'cycle': own.strftime('%Y-%m'),
                'label': payout_carry.carried_label(r)}

    rows = []
    # This cycle's rows first, then the carried ones (oldest cycle first).
    for r in sorted(payable, key=lambda x: (
            payout_carry.own_cycle(x) != cycle, payout_carry.own_cycle(x),
            x.policy.policy_no)):
        rows.append({'id': 'record-%d' % r.id, 'status': payouts.display_status(r),
                     'record_id': r.id, 'paid': True, 'cells': _cells(r, True),
                     'hold': _row_hold(r),
                     'carried': _row_carried(r),
                     # PAY-3: a paid row that pays NOTHING is marked as such -
                     # it is otherwise indistinguishable from one that paid.
                     'zero': _zero_marker(r, payout_holds.contribution(r, plan))})
    # ADJ-1 build note 4: each released adjustment as ITS OWN row under
    # the policy rows (the spec's line), before the held rows.
    for e in adj_rows:
        rows.append(_adjustment_mis_row(e, cycle))
    for r in sorted(held, key=lambda x: x.policy.policy_no):
        rows.append({'id': 'record-%d' % r.id, 'status': payouts.display_status(r),
                     'record_id': r.id, 'paid': False, 'cells': _cells(r, False),
                     'hold': None})

    t = _totals(payable, plan, adj_rows)
    adjustment = (_rounding_adjustment(t, payable, adj_rows)
                  if payable else None)
    # GAP-S5a R2: the recoveries this payout nets (the persisted fact for a
    # generated batch; the live selection before generation). The room a
    # live selection fits in is the MEMBERS' net (D-61).
    rec_rows = (_recovery_rows(partner_id, cycle, _totals(payable, plan)['net'],
                               batch)
                if payable else [])
    def _fact_total(values):
        vals = [v for v in values if v is not None]
        return _money(sum(vals, ZERO)) if vals else None

    fact_rows = list(payable) + list(held)
    totals = {
        'segment': '',
        # Her book writes 'Total' in the partner-name column; ours carries
        # the paid / adjustment count there too.
        'partner_name': 'Total (%d paid%s)' % (
            len(payable),
            (' + %d adjustment%s' % (len(adj_rows),
                                     '' if len(adj_rows) == 1 else 's'))
            if adj_rows else ''),
        'customer': '', 'issue_date': '', 'policy_no': '',
        'type_of_policy': '', 'plan_type': '', 'plan_name': '',
        'vehicle_type': '', 'company': '', 'gst_status': '',
        # Premium FACTS foot over every policy row on the sheet (held rows
        # included - their facts print), exactly the columns her book foots
        # (OD / TP / Net Premium / GST); Sum Assured and Final Total
        # Premium stay unfooted, as in her book.
        'sum_assured': None,
        'od': _fact_total([x.policy.od_amount for x in fact_rows]),
        'tp': _fact_total([x.policy.tp_amount for x in fact_rows]),
        'net_premium': _fact_total(
            [x.policy.net_premium for x in fact_rows]),
        'premium_gst': _fact_total(
            [x.policy.gst_amount for x in fact_rows]),
        'total_premium': None,
        'rate': None,
        'gross': _money(t['gross']), 'gst': _money(t['gst']),
        'fee_payable': _money(t['gross'] + t['gst']),
        'tds_pct': None,
        'tds': _money(t['tds']), 'net': _money(t['net']),
    }
    return {
        'doc_type': 'partner_mis',
        'title': 'Partner Payout MIS',
        'cycle': cycle.strftime('%Y-%m'),
        'cycle_label': _cycle_label(cycle),
        'partner': {
            'id': partner.id, 'name': partner.name,
            'partner_code': partner.partner_code,
            'gst_registered': partner.gst_registered,
            # AUD-B7-002: the basis the money was computed under.
            'tds_basis_label': _tds_basis_label(partner, payable, adj_rows),
            'emails': list(partner.emails or []),
        },
        'columns': columns,
        'rows': rows,
        'totals': totals if payable else None,
        # ADVICE FOOT: the signed paisa line that makes the totals row
        # cross-foot (gross + GST - TDS + adjustment = net). None when clean.
        'rounding_adjustment': _money(adjustment),
        # E7: the 50/50 renewal-hold block (absent when nothing is held).
        'renewal_hold': _renewal_hold_block(plan, payable),
        # GAP-S5a R2: the recoveries block - the cancelled policies whose
        # paid fee is deducted from this payout, and the amount payable
        # after them. Absent when nothing nets. The totals row above stays
        # the members' net (the advice reconciles to it).
        'recoveries': _recovery_block(rec_rows, t['net']),
        'amount_payable': _money(t['net'] - recoveries.recovered_total(rec_rows)
                                 if payable else None),
        # ADJ-1 build note 4: the adjustment lines block (absent when none
        # prints) - each entry with its reason; the rows above carry their
        # figures and the totals row foots them.
        'adjustments': _adjustment_block(adj_rows, cycle),
        # PAY-3 / AUD-P3-003: the zero verdict, on the document itself.
        'zero_payout': _zero_block(payable, plan, t),
        'held_excluded': _held_rows(held),
        # LATE-RELEASE-1: the policies paid here for an earlier cycle (the
        # rows above carry the marker), and the own-cycle policies this
        # payout does not pay. Absent when there are none.
        'carried_in': _carried_in_block(sheet, plan, rows=True),
        'carried_forward': _carried_forward_block(sheet, rows=True),
        # s71: the LOUD unapproved-members block, printed on the document
        # itself. Absent (None) once every payable member is signed.
        'unapproved': _unapproved_block(payable),
        'note': MIS_NOTE,
        # MOTOR-MIS-1: the one-line provenance footnote directly under the
        # table (finance 1.3 names the matrix; the Base column names the row).
        'footnote': MIS_FOOTNOTE,
        'brand': _brand(cycle),
    }


def _split_gst(gst_total):
    """Split a GST total into CGST + SGST so the two sum EXACTLY to the total (a
    naive /2 can drop a paise on an odd total). CGST rounds half-up; SGST takes
    the remainder.

    AUD-D1-005 (fixed s93): the `rounding=` argument is EXPLICIT because
    omitting it is not neutral. Decimal's context default is ROUND_HALF_EVEN,
    so the bare quantize contradicted this docstring AND the platform's own
    blessed rounding decision (D-1, s55: round-at-END ROUND_HALF_UP to paise) -
    an exact-half paisa landed on SGST instead of CGST (0.01 -> cgst 0.00;
    28677.97 -> cgst 14338.98 / sgst 14338.99).

    NO RUPEE MOVES either way: cgst + sgst has always equalled gst_total
    exactly, because sgst is the REMAINDER and never independently rounded.
    That is why this is attribution rather than money - and it is free to
    correct today because no payout advice has ever been generated on real
    data anywhere (AUD-D2-001; re-verified first-hand s93: 0 Document,
    0 PayoutBatch, 0 Invoice rows), so no issued document is contradicted.
    """
    cgst = (gst_total / 2).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    sgst = gst_total - cgst
    return cgst, sgst


def _gst_rate(payable, cycle, adjustments=()):
    """The GST rate the document PRINTS beside the GST amount - or None.

    Resolved from CalcConfig (ConfigKey.GST_PCT) at each record's OWN engine
    as_of - the same key and the same as_of rule the engine used to compute
    the amount - and returned only when every payable row agrees. This mirrors
    `_tds_rate` deliberately: a mixed book (a versioned GST change landing
    mid-cycle) returns None, the amount stays the real summed figure, and the
    document OMITS the rate rather than quoting one that does not belong to
    every row on it.

    Resolving once at the CYCLE for a book WITH rows would have been shorter
    and wrong: the amount is computed per record at the policy's own issue
    date, so a rate versioned mid-book would print a rate no row on the
    document was actually charged.

    With NO payable rows the cycle IS the right as_of, and this is not a
    softening of the rule: there is no row to disagree with, the GST block is
    'not applicable' (no amount at all), and the only thing the rate reaches
    is the descriptive place-of-supply sentence. Measured on hosted before
    this fallback existed, 4 of 18 partners - every one of them a
    nothing-payable partner - printed 'IGST.' where they had always read
    'IGST at 18%'.

    No money moves here - engine.py is still not imported and nothing is
    recomputed; this reads the same versioned DATA the engine read.
    """
    rates = set()
    for record in payable:
        policy = record.policy
        as_of = policy.issue_date or policy.start_date
        if as_of is None:
            return None
        value = payout_holds.resolve_gst_pct(as_of)
        if value is None:
            return None
        rates.add(Decimal(str(value)))
    # ADJ-1 build note 4: an adjustment line carries its own GST % snapshot
    # (the config effective for ITS cycle); a line charged at another rate
    # than the rows withholds the printed rate the same way a mixed book does.
    for entry in adjustments:
        if entry.gst_registered:
            rates.add(Decimal(str(entry.gst_pct)))
    if not rates:
        value = payout_holds.resolve_gst_pct(cycle)
        return Decimal(str(value)) if value is not None else None
    return rates.pop() if len(rates) == 1 else None


def _pct_label(rate):
    """A resolved rate as the documents print it (two decimals), or None.
    None is the WITHHELD case and every surface must omit the rate on it -
    never substitute a default."""
    if rate is None:
        return None
    return str(rate.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


# --- place of supply (finance ask 7, answered 2026-07-22) ------------------
# The three possible dispositions. INTRA and INTER decide how the SAME GST
# amount is PRESENTED (9+9 split vs a single 18); UNKNOWN is the honest third
# state and is the reason this is a resolver rather than a boolean.
INTRA_STATE = 'intra_state'
INTER_STATE = 'inter_state'
UNKNOWN_SUPPLY = 'unknown'


def place_of_supply(partner, as_of):
    """Resolve (disposition, home_state_code, partner_state_code) at `as_of`.

    Finance confirmed inter-state partners are in scope (ask 7, 2026-07-22): an
    out-of-state supply carries IGST @18% instead of CGST+SGST @9+9. The
    comparison needs BOTH sides - our own registered state (DocumentConfig
    HOME_STATE_CODE) and the partner's (Partner.state_code). Either one missing
    returns UNKNOWN.

    UNKNOWN is deliberately NOT coerced to intra-state, which is what the
    pre-2026-07-22 document assumed. That assumption was safe only while every
    partner was presumed local; now that IGST is in scope, silently printing
    CGST+SGST for a partner whose state we do not hold would put a WRONG TAX
    SPLIT on a partner-facing document. Instead the split is WITHHELD and the
    document says so - the document-layer form of NO SILENT WRONG PAYOUT.

    The GST AMOUNT and the NET PAYABLE are identical under all three outcomes
    (18% either way); only the presentation differs. No money moves here.
    """
    home = (document_config.home_state_code(as_of) or '').strip()
    theirs = (partner.state_code or '').strip()
    if not home or not theirs:
        return UNKNOWN_SUPPLY, home or None, theirs or None
    disposition = INTRA_STATE if home == theirs else INTER_STATE
    return disposition, home, theirs


def _state_label(code):
    """'27 - Maharashtra' for a known code, else None (never a raw guess)."""
    if not code:
        return None
    try:
        return '%s - %s' % (code, models.IndianState(code).label)
    except ValueError:
        return code


# s98: the RATES these sentences quote were the literals "9%" and "18%" while
# the AMOUNT beside them resolved from ConfigKey.GST_PCT at runtime - so a
# versioned GST change would have printed the OLD rate over the NEW amount, on
# a partner-facing line, with the suite still green. Every rate here is now
# interpolated from the same config the money came from, and the sentence
# reads without one when it cannot be resolved (never a default).
_SUPPLY_NOTE = {
    INTRA_STATE: ('Intra-state supply (%(partner)s to %(home)s): CGST + '
                  'SGST%(each)s.'),
    INTER_STATE: ('Inter-state supply (%(partner)s to %(home)s): IGST%(at)s.'),
}

_SUPPLY_UNKNOWN_NOTE = (
    'Place of supply NOT ON RECORD, so the CGST/SGST-vs-IGST split is '
    'withheld - it is not assumed. The GST amount and the net payable are '
    'unaffected (%(rate)s either way). Missing: %(missing)s.')


def _gst_block(partner, gst_total, as_of, rate=None):
    """The document's GST section + the place-of-supply provenance line.

    Returns (gst_dict, supply_dict). Three shapes, one amount:
      * intra-state -> cgst + sgst (exact-summing split), igst None
      * inter-state -> igst = the whole GST amount, cgst/sgst None
      * unknown     -> all three None + split_withheld True
    A non-GST-registered partner short-circuits to no GST lines at all.

    `rate` is the config-resolved GST percent (see _gst_rate) and drives EVERY
    printed rate on this block - the three pct fields and the supply sentence.
    None means it could not be resolved identically for every row, and then
    each pct is None and each surface omits the rate. The AMOUNT is unaffected
    in all cases: this is the paperwork half of CONFIG-NOT-CODE.
    """
    disposition, home, theirs = place_of_supply(partner, as_of)
    # AUD-B7-004: derived from the MONEY ON THIS PAGE, not from the partner
    # master. The master is mutable and this document's figures are not, so
    # reading applicability from the master is what let an advice print
    # 'GST not applicable' beside a net that still contained the GST -
    # measured on 10 of 17 real partners. If there is GST in the money, GST
    # applies; that is not an opinion the master can overrule after the
    # fact. (A registered partner with no GST in the money reads the same
    # as before: not applicable, and the zero_payout block explains why.)
    applicable = gst_total > ZERO

    cgst = sgst = igst = None
    if applicable and disposition == INTRA_STATE:
        cgst, sgst = _split_gst(gst_total)
    elif applicable and disposition == INTER_STATE:
        igst = gst_total

    # The full rate rides IGST; each intra-state half rides CGST and SGST.
    full_pct = _pct_label(rate)
    half_pct = _pct_label(rate / 2) if rate is not None else None

    missing = []
    if not home:
        # PAY-4: a FOURTH hardcoded entity name, on a partner-facing line the
        # audit's three-site count did not reach - this note prints on the
        # advice whenever the place of supply is unknown.
        missing.append('the registered state of %s (document config)'
                       % document_config.entity_name_or_marker(as_of))
    if not theirs:
        missing.append("the partner's registered state")

    if disposition == UNKNOWN_SUPPLY:
        note = _SUPPLY_UNKNOWN_NOTE % {
            'rate': ('%s%%' % full_pct) if full_pct else 'the same rate',
            'missing': ' and '.join(missing)}
    else:
        note = _SUPPLY_NOTE[disposition] % {
            'partner': _state_label(theirs), 'home': _state_label(home),
            'each': (' at %s%% each' % half_pct) if half_pct else '',
            'at': (' at %s%%' % full_pct) if full_pct else ''}

    gst = {
        'applicable': applicable,
        'disposition': disposition,
        'intra_state': disposition == INTRA_STATE,
        'split_withheld': applicable and disposition == UNKNOWN_SUPPLY,
        'cgst_pct': half_pct, 'cgst': _money(cgst),
        'sgst_pct': half_pct, 'sgst': _money(sgst),
        'igst_pct': full_pct, 'igst': _money(igst),
        'total': _money(gst_total),
    }
    supply = {
        'disposition': disposition,
        'home_state': _state_label(home),
        'partner_state': _state_label(theirs),
        'note': note,
    }
    return gst, supply


def _record_as_of(record):
    """The date the engine computed this record at (issue date, fallback
    start date - engine.calculate_for_policy's own rule). None means the
    engine could not have priced it."""
    policy = record.policy
    return policy.issue_date or policy.start_date


def _tds_overridden(record):
    """True when a human deliberately overrode this record's tds_pct through
    the audited approval-edit path (approvals._MONEY_SHAPE_FIELDS carries
    'tds_pct').

    An override IS the deliberate decision the drift refusal exists to
    force, so it must not be refused a second time. It is read from the
    Approval trail rather than inferred from the number, because a rate
    that merely HAPPENS to equal the other basis's rate is not an override
    and a rate deliberately set to the current basis's value still is one.
    Evaluated in Python, not with a JSONField `has_key` lookup, to keep the
    query backend-neutral (SQLite local, PostgreSQL hosted).
    """
    for approval in record.policy.approvals.all():
        if 'tds_pct' in (approval.after_values or {}):
            return True
    return False


def tds_basis_drift(partner, payable, adjustments=()):
    """None when every payable row's stored `tds_pct` is still the rate the
    partner's CURRENT `tds_basis` resolves to at that row's own as_of; a
    LOUD sentence naming the disagreement otherwise.

    AUD-B7-002. `Partner.tds_basis` is editable in place (AUD-B7-001: the
    bare Django admin, no app-role gate, no AuditLog) while `record.tds_pct`
    is a SNAPSHOT taken at calculation. Nothing re-validated one against the
    other, so an edit after calculation left the batch deducting at the OLD
    rate while every document printed the NEW basis label beside it. The two
    configured rates differ by a full percentage point, so this is money,
    not wording - and it PAYS rather than HOLDS, which is what makes it
    shippable-looking and dangerous.

    This REFUSES rather than recomputing. Re-deriving the money here would
    move a blessed figure outside the engine on a document build - exactly
    what seam (a) forbids - and would silently pay a number nobody signed
    off. The correction is a human act: re-run the calculation for the
    cycle, or record the override.

    IT SPEAKS ONLY WHEN THE CONFIG CAN ANSWER, and that narrowness is
    deliberate. The first cut refused whenever a row could not be verified -
    including when NO TDS rate is configured at that date for any basis -
    and that fired on 63 cases in the suite that have nothing to do with a
    basis edit. Missing config is a REAL but DIFFERENT defect, and it
    already has its own gate one layer up: engine.calculate_for_policy
    HOLDS with "No TDS %% configured for tds_basis=..." rather than pricing,
    so a CALCULATED record always had a rate at its own as_of. A check that
    fires on causes it cannot distinguish gets read as noise and then
    switched off - the same reason the retired-claim register keeps its
    values narrow. So: no configured rate anywhere at that date means this
    function cannot see drift and says nothing; a rate that resolves for
    SOME basis but not the stored one is attributable, and is refused.
    """
    if not payable and not adjustments:
        return None
    live_basis = partner.tds_basis
    try:
        live_label = models.TdsBasis(live_basis).label
    except ValueError:
        live_label = live_basis
    lines = []
    # ADJ-1 build note 4: an adjustment line snapshots the BASIS itself, so
    # the question needs no config to answer - a released entry derived
    # under a basis the partner no longer has is refused the same way.
    for entry in adjustments:
        if entry.tds_basis != live_basis:
            lines.append(
                '  %s (adjustment %d): derived under basis %s at %s%%, but the '
                'partner is now %s.'
                % (adjustment_lines.advice_line_label(entry), entry.pk,
                   entry.tds_basis, entry.tds_pct, live_basis))
    for record in payable:
        if _tds_overridden(record):
            continue
        as_of = _record_as_of(record)
        stored = record.tds_pct
        if as_of is None or stored is None:
            # Undatable or unpriced: other gates own these (the engine holds
            # without a date; the CALCULATED money-shape CheckConstraint
            # rejects a partial record). Nothing here is evidence of a basis
            # edit, so this function does not claim one.
            continue
        expected = payout_holds.resolve_tds_pct(live_basis, as_of)
        if expected is None:
            other = [b for b in models.TdsBasis.values
                     if b != live_basis
                     and payout_holds.resolve_tds_pct(b, as_of) is not None]
            if not other:
                # No TDS rate is configured for ANY basis at this date, so
                # the question cannot be asked. See the docstring: this is
                # the engine's hold, not this function's refusal.
                continue
            lines.append(
                '  %s: no TDS %% is configured for basis %s on-or-before %s, '
                'though %s resolves - so the stored %s%% cannot have come '
                'from the basis now on the partner.'
                % (record.policy.policy_no, live_basis, as_of,
                   '/'.join(other), stored))
            continue
        if Decimal(str(expected)) != Decimal(str(stored)):
            lines.append(
                '  %s: stored %s%% (at %s), but basis %s resolves to %s%% '
                'on that date.'
                % (record.policy.policy_no, stored, as_of, live_basis,
                   expected))
    if not lines:
        return None
    return (
        "%s's TDS basis is now %s, but %d payable polic(y/ies) were computed "
        "at a different rate:\n%s\n"
        "The money was snapshotted at calculation and this basis was changed "
        "afterwards, so the document would state one basis and deduct at "
        "another. Nothing is recomputed here (that is the engine's job, "
        "under sign-off): RE-RUN THE CALCULATION for this cycle so the "
        "figures follow the basis, or record the change as an audited "
        "per-record override. (AUD-B7-002.)"
        % (partner.name, live_label, len(lines), '\n'.join(lines)))


def _tds_basis_label(partner, payable, adjustments=()):
    """The TDS basis label a document may print: the basis the STORED money
    was actually computed under, or None (withheld).

    Derived from the snapshot WHERE THE CONFIG CAN ATTRIBUTE IT, never
    re-read from the partner master when it can. The master is mutable and
    the snapshot is not, so reading the label from the master is what let a
    document describe a figure with an attribute the figure was not computed
    from.

    THE FALLBACK, and why it is not the defect coming back. When the stored
    rate matches no configured basis at that date - or matches two, or the
    rows disagree with each other - the snapshot cannot name a basis, and
    the partner's current basis is returned. In that state `tds_basis_drift`
    is equally blind, so the fallback never overrides a detectable
    disagreement: wherever the two could differ, this returns the snapshot's
    answer and generate refuses. It is the state the engine's own config
    hold prevents from arising on a priced record in the first place.
    """
    def _current():
        try:
            return models.TdsBasis(partner.tds_basis).label
        except ValueError:
            return partner.tds_basis

    labels = set()
    # ADJ-1 build note 4: an adjustment line names its basis outright.
    for entry in adjustments:
        labels.add(entry.tds_basis)
    for record in payable:
        as_of = _record_as_of(record)
        if as_of is None or record.tds_pct is None:
            return _current()
        stored = Decimal(str(record.tds_pct))
        matched = [b for b in models.TdsBasis.values
                   if (lambda v: v is not None
                       and Decimal(str(v)) == stored)(
                           payout_holds.resolve_tds_pct(b, as_of))]
        if len(matched) != 1:
            return _current()
        labels.add(matched[0])
    if len(labels) != 1:
        return _current()
    return models.TdsBasis(labels.pop()).label


def _tds_rate(payable, adjustments=()):
    """The TDS rate shown on the invoice: the partner's single entity-basis rate
    if every payable row shares it (they do - it is the partner's basis), else
    None (the amount stays the real summed figure; explainability, not a
    recompute). ADJ-1 build note 4: the adjustment lines' own TDS %
    snapshots join the set - a line at another rate withholds it."""
    rates = {Decimal(str(r.tds_pct)) for r in payable if r.tds_pct is not None}
    rates |= {Decimal(str(e.tds_pct)) for e in adjustments
              if e.tds_pct is not None}
    if len(rates) != 1:
        return None
    rate = rates.pop()
    # print at the records' own 2dp when the value is exactly that (a line's
    # 4dp snapshot of 2.0000 reads 2.00, as it always has); keep a finer
    # config value as stored
    two = rate.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return _money(two if two == rate else rate)


def _advice_date(batch, freshly_generated=False):
    """INVOICE-DATE-1 (Tanish 2026-09-21): the date the advice's CURRENT
    bytes were created. A generated/staged batch has a frozen advice
    document, and its store moment IS the creation date - so the JSON
    preview and the frozen .xlsx can never disagree about when the
    instrument was made. Before generation the preview is being derived
    right now, so today is the truthful date. Generate-time rendering
    passes freshly_generated=True: the OLD frozen copy (about to be
    superseded) must not stamp its date onto the NEW bytes."""
    if not freshly_generated and batch is not None \
            and batch.status in _DOCS_BUILT_STATUSES:
        doc = documents.latest_for_batch(
            batch, models.DocumentKind.PAYOUT_ADVICE)
        if doc is not None:
            return timezone.localdate(doc.created_at)
    return timezone.localdate()


def partner_payout_advice(cycle, partner_id, freshly_generated=False):
    """The Partner Payout Advice document payload (finance ask 7, 2026-07-22:
    the instrument is a PAYOUT ADVICE, not a tax invoice / credit note).

    BeyondSure raises it on the partner's behalf, advising what is being paid
    for the cycle's referrals: taxable value, GST, TDS, net payable. The net
    RECONCILES EXACTLY to the Partner MIS net (both sum the same payable
    members). A non-GST-registered partner shows 'GST not applicable' with no
    GST lines. The CGST+SGST vs IGST presentation comes from place_of_supply()
    - and is WITHHELD, never assumed, when either state is not on record.

    HSN/SAC and payment terms (mandatory fields per the 2026-07-21 template
    reading) print from DocumentConfig; unset renders 'not on record' rather
    than an invented code.

    ADJ-1 build note 4 (D-39): a RELEASED partner adjustment is additional
    referral fee. It prints as ITS OWN line above the taxable value
    ('Adjustment - <kind>', the server's label, beside the policy rows'
    referral fees) and foots into the same taxable value, GST, TDS and net
    payable - so the advice still reconciles to the MIS exactly, and the GST
    and TDS the document states are the whole document's.
    """
    partner = models.Partner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise KeyError(partner_id)
    sheet = _sheet(cycle, partner_id)
    payable = sheet.payable
    # E7: a refused plan raises here -> the document views' LOUD 400.
    plan = sheet.hold_plan()
    batch = _latest_batch(cycle, partner_id)
    # ADJ-1 build note 4: the released adjustment lines this advice prints
    # (the persisted set of a generated batch, else the live selection),
    # footed WITH the members into the four totals.
    adj_rows = _adjustment_rows(partner_id, cycle, batch) if payable else []
    advice_date = _advice_date(batch, freshly_generated)
    t_members = _totals(payable, plan)
    t = _totals(payable, plan, adj_rows)
    adjustment = (_rounding_adjustment(t, payable, adj_rows)
                  if payable else None)
    # GAP-S5a R2: the same recovery rows the MIS prints (one derivation);
    # the room is the MEMBERS' net (D-61).
    rec_rows = (_recovery_rows(partner_id, cycle, t_members['net'], batch)
                if payable else [])
    recovered = recoveries.recovered_total(rec_rows)

    gst_registered = partner.gst_registered
    # AUD-B7-004: the 'no GST is charged' sentence may not appear beside a
    # net that carries GST. Keyed on the money FIRST, then on the master -
    # so a registered partner with a genuinely zero payout still reads
    # exactly as it did before this change.
    gst_in_the_money = t['gst'] > ZERO
    gst, supply = _gst_block(partner, t['gst'], cycle,
                             _gst_rate(payable, cycle, adj_rows))

    code = partner.partner_code or ('P%d' % partner.id)
    advice_no = '%s-%s-%s' % (INSTRUMENT_NO_PREFIX, cycle.strftime('%Y%m'), code)

    return {
        'doc_type': INSTRUMENT_DOC_TYPE,
        'title': INSTRUMENT_TITLE,
        'advice_no': advice_no,
        'cycle': cycle.strftime('%Y-%m'),
        'cycle_label': _cycle_label(cycle),
        # INVOICE-DATE-1: WHEN the advice was made, beside the cycle it
        # pays (Tanish 2026-09-21: the partner must see the creation
        # date, not only the month being paid).
        'advice_date': advice_date.isoformat(),
        'advice_date_label': advice_date.strftime('%d %b %Y'),
        'raised_on_behalf': True,
        'supplier': {   # the partner supplies the referral service
            'name': partner.name,
            'partner_code': partner.partner_code,
            'gst_registered': gst_registered,
            'gstin': partner.gstin or None,
            'state': supply['partner_state'],
            # PARTNER-DOC-FMT-1 (finance 2026-10-08): the partner's PAN and
            # registered address, from the master; None prints "not on
            # record", never a guess.
            'pan': partner.pan or None,
            'address': partner.registered_address or None,
        },
        'recipient': {  # the paying entity (D-14, from document config)
            'name': document_config.entity_name_or_marker(cycle),
            'state': supply['home_state'],
            # PARTNER-DOC-FMT-1: its registered address, GSTIN and PAN -
            # document settings, dated and audited like the entity name.
            'address': document_config.entity_address(cycle),
            'gstin': document_config.entity_gstin(cycle),
            'pan': document_config.entity_pan(cycle),
        },
        'taxable_value': _money(t['gross']),
        # ADJ-1 build note 4: the taxable value's composition when adjustment
        # lines are on the advice - the policy rows' referral fees, then each
        # line (the `adjustments` block below) - so the line prints as its
        # own line and the taxable value visibly foots them.
        'referral_fees': _money(t_members['gross']) if payable else None,
        'hsn_sac': document_config.hsn_sac_code(cycle),
        'payment_terms': document_config.payment_terms(cycle),
        'gst': gst,
        'place_of_supply': supply,
        'tds': {
            'section': '194H',
            'pct': _tds_rate(payable, adj_rows),
            # AUD-B7-002: from the SNAPSHOT the money came from, not from
            # the mutable partner master. Withheld rather than guessed.
            'basis_label': _tds_basis_label(partner, payable, adj_rows),
            'amount': _money(t['tds']),
        },
        # E7: the 50/50 renewal-hold block. taxable_value is ALREADY net of
        # the held gross (GST/TDS are computed on the paid half - Q3);
        # full_gross - held_total = the taxable value advised.
        'renewal_hold': _renewal_hold_block(plan, payable),
        # PAY-3 / AUD-P3-003: the same zero verdict the MIS carries - the two
        # documents leave together and must never disagree about it.
        'zero_payout': _zero_block(payable, plan, t),
        # ADVICE FOOT: the signed paisa line that makes the printed vertical
        # arithmetic foot (taxable + GST - TDS + adjustment = net payable).
        # None when clean; rides the non-net side - net is never adjusted.
        'rounding_adjustment': _money(adjustment),
        'net_payable': _money(t['net']),
        'reconciles_to_mis': _money(t['net']),
        # GAP-S5a R2: the deduction for cancelled policies and what is
        # actually paid. net_payable stays the members' net (the anchor the
        # MIS reconciles to); amount_payable == net_payable when none nets.
        'recoveries': _recovery_block(rec_rows, t['net']),
        'amount_payable': _money(t['net'] - recovered) if payable else None,
        # ADJ-1 build note 4: the adjustment lines block (absent when none
        # prints) - each entry its own line with its reason and figures.
        'adjustments': _adjustment_block(adj_rows, cycle),
        # LATE-RELEASE-1: of the policies advised here, the ones carried
        # from an earlier cycle (inside the figures above).
        'carried_in': _carried_in_block(sheet, plan),
        'policies': len(payable),
        'legal_note': ('Instrument confirmed by finance 2026-07-22: a payout '
                       'advice (not a tax invoice or credit note).'),
        'gst_not_applicable_note': (
            None if (gst_in_the_money or gst_registered) else
            'The partner is not GST-registered, so no GST is charged on the '
            'referral fee.'),
        # s71: the LOUD unapproved-members block (same shape as the MIS's).
        'unapproved': _unapproved_block(payable),
        'brand': _brand(cycle),
    }


# ---------------------------------------------------------------------------
# Stored documents (E2): the frozen artifacts persisted at generate time
# ---------------------------------------------------------------------------

# The document-slug (URL segment) -> DocumentKind map the served-document
# endpoint uses. Single source; views.py mirrors it, never redeclares.
DOC_KIND_BY_SLUG = {
    'mis': models.DocumentKind.PARTNER_MIS,
    'invoice': models.DocumentKind.PAYOUT_ADVICE,
}

# Batch statuses whose documents are BUILT + frozen - a stored copy exists to
# serve instead of a live re-derivation.
_DOCS_BUILT_STATUSES = (
    models.PayoutBatchStatus.GENERATED,
    models.PayoutBatchStatus.STAGED,
    models.PayoutBatchStatus.SENT,
    models.PayoutBatchStatus.PAID,
)


def _doc_ref(doc):
    """The reserved-field reference string for a stored Document (populates the
    proposal's PayoutBatch.mis_file_ref / Invoice.doc_ref slots; the served
    endpoint resolves the real bytes via the batch->kind relation, not by
    parsing this)."""
    return 'doc:%d' % doc.pk


def _workbook_bytes(wb):
    """An openpyxl Workbook -> the .xlsx bytes (frozen at generate time)."""
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _store_generated_document(cycle, partner, batch, kind, actor):
    """Render one outbound document from the payable scope that footed the batch
    and persist its bytes as a frozen Document (supersede the batch's prior
    same-kind row on a re-generate). Returns the Document."""
    if kind == models.DocumentKind.PARTNER_MIS:
        payload = partner_mis_document(cycle, partner.id)
        wb = invoices_export.build_partner_mis_xlsx(payload)
        filename = ('concord-partner-mis-%d-%s.xlsx'
                    % (partner.id, cycle.strftime('%Y-%m')))
    else:
        payload = partner_payout_advice(cycle, partner.id,
                                        freshly_generated=True)
        wb = invoices_export.build_payout_advice_xlsx(payload)
        filename = ('concord-payout-advice-%d-%s.xlsx'
                    % (partner.id, cycle.strftime('%Y-%m')))
    return documents.store(
        kind, filename, XLSX_CONTENT_TYPE, _workbook_bytes(wb),
        payout_batch=batch, partner=partner, actor=actor, supersede=True)


def signed_invoice_document(cycle, partner_id):
    """The stored partner-SIGNED invoice PDF for the partner's cycle batch,
    or None (SIGNED-INVOICE-1)."""
    batch = _latest_batch(cycle, partner_id)
    if batch is None:
        return None
    return documents.latest_for_batch(
        batch, models.DocumentKind.PARTNER_INVOICE)


def signed_invoice_info(cycle, partner_id):
    """The drawer's descriptor of the stored signed copy, or None."""
    doc = signed_invoice_document(cycle, partner_id)
    if doc is None:
        return None
    return {
        'document_id': doc.pk,
        'filename': doc.original_filename,
        'byte_size': doc.byte_size,
        'sha256': doc.sha256,
        'uploaded_at': doc.created_at.isoformat(),
        'uploaded_by': (doc.generated_by.username
                        if doc.generated_by_id else None),
    }


def store_signed_invoice(cycle, partner_id, filename, data, actor):
    """SIGNED-INVOICE-1: attach the partner-signed PDF to the cycle's
    generated batch. Refuses when no batch is generated (there is nothing to
    sign yet), refuses anything that does not read as a PDF, refuses an
    oversize file; a re-upload SUPERSEDES the prior copy and both stores are
    audited (documents.store). The bytes are frozen once stored (E2)."""
    partner = models.Partner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise KeyError(partner_id)
    batch = _latest_batch(cycle, partner_id)
    if batch is None or batch.status not in _DOCS_BUILT_STATUSES:
        raise ValueError(
            'No generated payout batch for %s - generate the payout first. '
            'The signed copy attaches to the batch it signs.'
            % _cycle_label(cycle))
    name = (filename or '').strip()
    data = bytes(data or b'')
    if not data.startswith(b'%PDF-'):
        raise ValueError(
            'Only a signed PDF is accepted here - %s does not read as a '
            'PDF file. Upload the signed copy of the payout advice.'
            % (repr(name) if name else 'the upload'))
    if len(data) > SIGNED_INVOICE_MAX_BYTES:
        raise ValueError(
            'The file is %.1f MB - the signed-copy limit is 10 MB.'
            % (len(data) / (1024.0 * 1024.0)))
    documents.store(
        models.DocumentKind.PARTNER_INVOICE, name or 'signed-invoice.pdf',
        'application/pdf', data,
        payout_batch=batch, partner=partner, actor=actor, supersede=True)
    return signed_invoice_info(cycle, partner_id)


def stored_document(cycle, partner_id, doc_slug):
    """The frozen Document for a generated/staged batch's <mis|invoice>, or None
    when the batch is not yet generated (the caller serves the live
    re-derivation instead). Single-sources the batch->kind resolution the served
    document endpoint uses.

    NOTE (AUD-D1-006): None here means "no frozen copy", which is TWO
    different facts. Ask `frozen_copy_missing_reason` which one it is before
    falling through to a live re-derivation - one of them is legitimate and
    the other is E2 breaking silently."""
    kind = DOC_KIND_BY_SLUG.get(doc_slug)
    if kind is None:
        return None
    batch = _latest_batch(cycle, partner_id)
    if batch is None or batch.status not in _DOCS_BUILT_STATUSES:
        return None
    return documents.latest_for_batch(batch, kind)


def frozen_copy_missing_reason(cycle, partner_id, doc_slug):
    """LOUD sentence when this batch IS built but its frozen copy is GONE;
    None in every other case (AUD-D1-006, s107 follow-on 48).

    THE GAP THIS CLOSES. E2's promise is that once a batch is generated the
    bytes rendered at generate time are what a re-download serves, so a
    figure can never drift between the sheet a partner was sent and the
    sheet we hand them again. `stored_document` returns None both when the
    batch was never generated - legitimate, re-derive the preview - and when
    a generated batch's Document row has been lost. The second case used to
    take the same branch, so a batch frozen weeks ago silently served a LIVE
    re-derivation off today's records, with nothing on the file or the
    response saying so. That is exactly the drift E2 exists to make
    impossible, invisible in the one place it was promised.

    The way out named here is the one that EXISTS from the batch's own state
    (FM-13). A SENT or PAID batch has none - `batch_acted_on` makes
    `regenerate_block` refuse, deliberately, because re-footing money that
    has left the building is worse than a missing file - so that sentence
    says the copy must be restored rather than offering a button that would
    be refused.
    """
    kind = DOC_KIND_BY_SLUG.get(doc_slug)
    if kind is None:
        return None
    batch = _latest_batch(cycle, partner_id)
    if batch is None or batch.status not in _DOCS_BUILT_STATUSES:
        return None                      # never generated - re-derive freely
    if documents.latest_for_batch(batch, kind) is not None:
        return None                      # the frozen copy is right there
    label = models.PayoutBatchStatus(batch.status).label
    # LEDGER-UX-2 item 2: before advising a re-generate, ask whether the
    # generate would actually SUCCEED - the old advice sent people to a
    # button the reconciliation gate (or a drift refusal) then refused.
    records = _partner_records(cycle, partner_id)
    payable, held = _split(records)
    if not payable:
        gate = _blocked_reason(held)
    else:
        adj_rows = _adjustment_rows(partner_id, cycle, batch)
        gate = (generate_drift_block(cycle, batch.partner, payable, adj_rows)
                or _reconcile_block(
                    payable, unreconciled_note(cycle, records=payable)))
    gate_note = ('' if gate is None else
                 ' NOTE: a re-generate is currently REFUSED for this '
                 'partner - %s Resolve that first.' % gate)
    if batch.status == models.PayoutBatchStatus.STAGED:
        way_out = ('Withdraw the batch back to Generated (it is a status act '
                   '- no total moves, nothing is unlinked), then re-generate '
                   'it to render a fresh frozen copy.') + gate_note
    elif regenerate_block(batch) is None:
        way_out = ('Re-generate the batch: nothing has been acted on, so a '
                   're-generate is legitimate and will render the frozen '
                   'copy again.') + gate_note
    else:
        way_out = ('This batch has already left the building, so it cannot '
                   'be re-generated - re-footing money that has been sent or '
                   'paid is worse than a missing file. The stored document '
                   'has to be RESTORED from a backup; raise it rather than '
                   'sending a re-derived sheet, because there is no way to '
                   'show it matches what the partner received.')
    return ('The frozen copy of this %s is MISSING. Payout batch %s is %s, '
            'so the bytes rendered when it was generated are what a download '
            'must serve - and that document is not on record. Serving a live '
            're-derivation instead would silently hand out figures rebuilt '
            'from today\'s records, which may differ from what this batch '
            'was footed on, with nothing on the file to say which one it is. '
            '%s'
            % ('partner MIS' if doc_slug == 'mis' else 'payout advice',
               batch.pk, label, way_out))


# ---------------------------------------------------------------------------
# Writes: generate + stage-for-send (audited; seam (b) STAGED-only)
# ---------------------------------------------------------------------------

def _audit(actor, action, batch, before=None, after=None):
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=action,
        entity_type='PayoutBatch', entity_id=str(batch.pk),
        before_values=before, after_values=after)


def generate_drift_block(cycle, partner, payable, adj_entries):
    """LEDGER-UX-2 item 1: the three generate-time DRIFT refusals, in
    generate_batch's own order - the partner's TDS basis, an adjustment
    line's GST snapshot, a member's stored GST vs the master. Derived ONCE
    here so the drawer withholds Generate with EXACTLY the sentence the
    press would have returned, and the two can never disagree. None when
    nothing has drifted."""
    drift = tds_basis_drift(partner, payable, adj_entries)
    if drift is not None:
        return drift
    adj_gst_drift = [e for e in adj_entries
                     if e.gst_registered != partner.gst_registered]
    if adj_gst_drift:
        return (
            "%s is now %sGST-registered, but %d released adjustment(s) were "
            "derived under the opposite registration: %s. A released "
            "adjustment's figures are final - raise a correcting adjustment "
            "or reverse the master edit; nothing here recomputes a released "
            "figure."
            % (partner.name, '' if partner.gst_registered else 'NOT ',
               len(adj_gst_drift),
               ', '.join('%s (adjustment %d, %s)'
                         % (adjustment_lines.advice_line_label(e, cycle),
                            e.pk, _money(e.net_payable))
                         for e in adj_gst_drift)))
    gst_drift = payout_holds.gst_registration_drift(payable)
    if gst_drift:
        return (
            "%s's stored GST no longer follows from the partner master on "
            "%d polic(y/ies):\n%s\nNothing is recomputed here (that is the "
            "engine's job, under sign-off): RE-RUN THE CALCULATION for this "
            "cycle, or reverse the master edit. (AUD-B7-004.)"
            % (partner.name, len(gst_drift),
               '\n'.join('  ' + m for m in gst_drift)))
    return None


@transaction.atomic
def generate_batch(cycle, partner_id, actor=None):
    """Generate (or re-generate) a partner's run-1 payout batch for the cycle:
    compute the four totals from the payable members in Python, persist them on
    the PayoutBatch (status GENERATED), link the member records, create the
    PARTNER invoice, and audit it. LOUD ValueError (-> 400) when the partner has
    NO payable policy - an on-hold partner is never given a fabricated zero
    document (NO SILENT WRONG PAYOUT).

    Re-generating refreshes the run-1 batch ONLY while it is still DRAFT /
    GENERATED and unsettled: once it is staged (or a payment / TDS / GST
    deposit is recorded against it) a re-generate is a LOUD refusal, because it
    would silently re-foot money that was already acted on and delete the
    frozen document that was sent (regenerate_block - slice 1). A supplementary
    mid-cycle run is a separate (future) action (GAP-S5b run_no).
    Returns the refreshed detail."""
    partner = models.Partner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise KeyError(partner_id)
    # s91 - THE PAY POINT. calc_runs guards the MINT point, but records can
    # predate the switch (or arrive by an audited EDIT override), so the
    # payout side refuses independently rather than trusting that nothing
    # upstream ever produced a figure. Function-local import: partners
    # imports models only, so this cannot invert the layering.
    non_payable = _non_payable_block(partner)
    if non_payable is not None:
        raise ValueError(non_payable)
    # SLICE 1 - the lifecycle guard, FIRST: before the scope is read and long
    # before anything is written. The batch row is locked for the rest of this
    # transaction so a concurrent stage cannot slip in behind the check.
    current = _latest_batch_for_update(cycle, partner_id)
    blocked = regenerate_block(current)
    if blocked is not None:
        raise ValueError(blocked)
    # LATE-RELEASE-1: the sheet, with the carry row locks taken - a
    # policy released after its own payout closed joins this one, and a
    # concurrent generate of another cycle for the same partner cannot
    # take the same policy (payout_carry rule 3).
    sheet = _sheet(cycle, partner_id, lock=True)
    payable = sheet.payable
    if not payable:
        raise ValueError(
            'Cannot generate a payout for %s - it has no payable policy this '
            'cycle (every policy is held or unresolved). A held policy is never '
            'paid on an estimate.%s'
            % (partner.name,
               ''.join(' ' + reason for _r, reason in sheet.held_back)))

    # ADJ-1 build note 4: the RELEASED adjustments this batch prints - the
    # partner's unprinted ones due by this cycle, ROW-LOCKED for the rest of
    # the transaction (a concurrent generate of another cycle waits, then
    # sees the link), plus the lines this batch already printed (a
    # re-generate re-selects them after unapply). Their figures foot WITH
    # the members', so every belt below sees them too.
    to_print = sorted(
        adjustment_lines.lock_for(partner.id, cycle)
        + adjustment_lines.applied_on(current),
        key=lambda e: (e.cycle_month, e.pk))

    # AUD-B7-002 / AUD-B7-004: the three drift questions - the partner's
    # TDS basis, an adjustment line's GST snapshot, a member's stored GST
    # vs the master - BEFORE the write, like every other guard here. ONE
    # derivation (generate_drift_block), shared with build_detail so the
    # drawer withholds Generate with exactly this sentence (LEDGER-UX-2
    # item 1) instead of offering a press that returns it.
    drift_block = generate_drift_block(cycle, partner, payable, to_print)
    if drift_block is not None:
        raise ValueError(drift_block)

    # s71: who has signed. Computed BEFORE anything is written so the refusal
    # branch (when REQUIRE_APPROVAL_TO_GENERATE flips after 2026-08-15) denies
    # before the write, and so the count lands on the audit row either way.
    unsigned = _unapproved(payable)
    if unsigned and REQUIRE_APPROVAL_TO_GENERATE:
        raise ValueError(
            'Cannot generate a payout for %s - %d of %d payable policies '
            'carry no approval: %s. Send them through the approval chain '
            'first.'
            % (partner.name, len(unsigned), len(payable),
               ', '.join(r.policy.policy_no for r in unsigned)))

    # PAY-1 / AUD-P1-002: is this BATCH reconciled? Computed BEFORE the write
    # so the refusal branch (when REQUIRE_RECONCILED_TO_GENERATE is flipped)
    # denies before anything is written, and so the fact lands on the audit
    # row either way - this cycle WARNS and records, which is a stated
    # decision, and the audit row is the evidence that it did.
    # PER-RECORD over the payable members (refuter s107): a cycle-level
    # check was satisfied by ANY one per-insurer scoped run, so a record
    # whose insurer never sent a statement would have generated with no
    # item, no hold and no word - the exact silent-unreconciled-pay the
    # RECONGATE-1 flip exists to end.
    unreconciled = unreconciled_note(cycle, records=payable)
    recon_block = _reconcile_block(payable, unreconciled)
    if recon_block is not None:
        raise ValueError(recon_block)

    # E7: derive the 50/50 hold plan. A refusal (rule fires unparameterized /
    # consistency-belt failure) raises -> LOUD 400, nothing written. A
    # carried record derives on its OWN cycle (LATE-RELEASE-1 rule 4).
    plan = sheet.hold_plan()
    # The members' own foot (the recovery room, D-61) and the whole foot with
    # the adjustment lines (what the batch persists and the documents print).
    t_members = _totals(payable, plan)
    t = _totals(payable, plan, to_print)
    batch, created = models.PayoutBatch.objects.get_or_create(
        month=cycle, partner=partner, run_no=1,
        defaults={'status': models.PayoutBatchStatus.DRAFT})
    before = None if created else {
        'status': batch.status,
        'total_net_payable': _money(batch.total_net_payable),
        'total_adjustments': _money(batch.total_adjustments),
        'total_recovered': _money(batch.total_recovered),
    }
    # GAP-S5a R2: a re-generate re-selects recoveries from the OPEN set as
    # it stands now, so this batch's earlier applications are re-opened
    # FIRST (audited per row) and the stored figure reset before the net is
    # re-footed - the recovered-within-net constraint must hold at every
    # save.
    recoveries.unapply_from_batch(batch, actor)
    # ADJ-1 build note 4: likewise, this batch's earlier adjustment lines
    # are unlinked FIRST (audited per row) and re-linked below from the
    # locked set - so a re-generate prints exactly the released set as it
    # stands now, once.
    adjustment_lines.unapply_from_batch(batch, actor)
    batch.total_gross_referral = t['gross']
    batch.total_gst = t['gst']
    batch.total_tds = t['tds']
    batch.total_net_payable = t['net']
    batch.total_recovered = ZERO
    batch.total_adjustments = ZERO
    batch.status = models.PayoutBatchStatus.GENERATED
    batch.save()

    # GAP-S5a R2 / D-61: net the partner's OPEN recoveries into this batch -
    # oldest first, whole ones that fit within the MEMBERS' net (an
    # adjustment line never widens the room). The four totals above are the
    # whole document's; amount_payable (net - recovered) is what the ledger
    # settles and the advice prints.
    applied = recoveries.apply_to_batch(batch, t_members['net'], actor)
    batch.total_recovered = recoveries.recovered_total(applied)
    # ADJ-1 build note 4: link the lines the foot above was computed on -
    # each its own advice line - and record their net as 'of which'. The
    # locked set and the linked set must be the same set: if a generate
    # that committed ahead of us printed one elsewhere the foot is wrong,
    # so refuse and roll back rather than persist a figure the lines do
    # not add up to.
    # (unapply cleared the link on this batch's own lines in the database;
    # the objects in `to_print` still carry it, so re-read them before the
    # link - the row locks are held either way.)
    for e in to_print:
        e.refresh_from_db(fields=['payout_batch'])
    printed = adjustment_lines.apply_to_batch(batch, actor, entries=to_print)
    if [e.pk for e in printed] != [e.pk for e in to_print]:
        raise ValueError(
            'The released adjustments moved under this generate (%d locked, '
            '%d linked) - another payout printed one of them first. Nothing '
            'was written; generate again.' % (len(to_print), len(printed)))
    batch.total_adjustments = adjustment_lines.adjustments_total(printed)
    batch.save(update_fields=['total_recovered', 'total_adjustments',
                              'updated_at'])

    # Link the payable members (the membership snapshot + delete-protection).
    # Held records are never members - they are not paid.
    member_ids = [r.id for r in payable]
    # LATE-RELEASE-1 - THE DOUBLE-PAY BELT. A record is linked only when it
    # is in no batch or already in this one, and every member the foot above
    # was computed on must take the link. A record another payout took in
    # the meantime (a carry committed ahead of us; its own cycle's batch
    # withdrawn and re-generated) fails the count, and the whole generate
    # rolls back - never two batches footed on one policy.
    linked = (models.CommissionRecord.objects
              .filter(id__in=member_ids)
              .filter(Q(payout_batch__isnull=True) | Q(payout_batch=batch))
              .update(payout_batch=batch))
    if linked != len(member_ids):
        raise ValueError(
            'The payable policies moved under this generate (%d footed, %d '
            'could be linked) - another payout took one of them first. '
            'Nothing was written; generate again.'
            % (len(member_ids), linked))
    # Drop any records no longer payable that were linked to this batch before.
    (models.CommissionRecord.objects
     .filter(payout_batch=batch).exclude(id__in=member_ids)
     .update(payout_batch=None))

    # E7: persist the hold plan as CommissionHold rows (supersedes this
    # batch's prior HELD rows; audited per hold; refuses over a RELEASED
    # hold - same transaction, so a refusal rolls the whole generate back).
    payout_holds.apply_holds(batch, plan, member_ids, actor)

    # The PARTNER referral invoice record (one per batch; the rendered document
    # is partner_payout_advice()). Refresh in place on a re-generate.
    invoice = batch.invoices.filter(
        party=models.InvoiceParty.PARTNER).order_by('id').first()
    if invoice is None:
        invoice = models.Invoice(
            payout_batch=batch, party=models.InvoiceParty.PARTNER)
    invoice.amount = t['net']
    invoice.gst_amount = t['gst']
    invoice.status = models.InvoiceStatus.RAISED
    invoice.save()

    # E2: persist the two OUTBOUND documents as frozen artifacts (rendered from
    # the same payable scope that footed the batch) and point the reserved refs
    # at the real stored bytes - replacing the old placeholder path strings.
    mis_doc = _store_generated_document(
        cycle, partner, batch, models.DocumentKind.PARTNER_MIS, actor)
    advice_doc = _store_generated_document(
        cycle, partner, batch, models.DocumentKind.PAYOUT_ADVICE, actor)
    batch.mis_file_ref = _doc_ref(mis_doc)
    batch.save(update_fields=['mis_file_ref', 'updated_at'])
    invoice.doc_ref = _doc_ref(advice_doc)
    invoice.save(update_fields=['doc_ref'])

    _audit(actor, 'payout_batch_generated', batch, before=before, after={
        'status': batch.status,
        'run_no': batch.run_no,
        'policies': len(payable),
        'total_net_payable': _money(batch.total_net_payable),
        # GAP-S5a R2: what was netted and what is actually paid (each
        # recovery also has its own RECOVERY_APPLIED audit row).
        'total_recovered': _money(batch.total_recovered),
        'amount_payable': _money(batch.amount_payable),
        'recoveries_applied': [r.pk for r in applied],
        'recovery_policy_nos': [r.cancellation.policy.policy_no
                                for r in applied],
        # ADJ-1 build note 4: which released adjustments print on it and
        # what the members alone were worth (each line also has its own
        # adjustment_applied audit row).
        'members_net_payable': _money(t_members['net']),
        'total_adjustments': _money(batch.total_adjustments),
        'adjustments_applied': [e.pk for e in printed],
        'adjustment_lines': [adjustment_lines.advice_line_label(e, cycle)
                             for e in printed],
        # LATE-RELEASE-1: which members were carried in from an earlier
        # cycle, and which the re-list belt held back - provable after
        # the fact from the audit row alone.
        'carried_policy_nos': [r.policy.policy_no for r in sheet.carried],
        'carried_from': sorted({payout_carry.own_cycle(r).strftime('%Y-%m')
                                for r in sheet.carried}),
        'carry_held_back': [r.policy.policy_no
                            for r, _reason in sheet.held_back],
        # E7: the withheld rollup (each hold also has its own audit row).
        'held_5050_count': len(plan),
        'held_5050_total': (_money(payout_holds.held_total(plan))
                            if plan else None),
        # s71: how many members were UNSIGNED at generate time, recorded on
        # the audit row so the governance gap is provable after the fact -
        # this cycle warns rather than refuses (a stated decision, not a
        # silent one), and this is the evidence that it did.
        'unapproved_members': len(unsigned),
        'unapproved_policy_nos': [r.policy.policy_no for r in unsigned],
        # PAY-1: WHICH moment this figure belongs to. A batch footed with
        # reconciled=False is provable after the fact as a pre-reconciliation
        # figure - the Rs 59,030.59 divergence AUD-P1-002 observed had no
        # trace of its own ordering anywhere.
        'cycle_reconciled': unreconciled is None,
        'reconciliation_run_id': (getattr(reconciled_run(cycle), 'id', None)),
    })
    return build_detail(cycle, partner_id, actor)


@transaction.atomic
def stage_batch(cycle, partner_id, actor=None):
    """Stage a GENERATED batch for send - STAGED only, NO dispatch path built
    (seam (b), mirrors U-8). LOUD ValueError (-> 400) when there is no generated
    batch to stage or it is not in GENERATED state. Audited. Returns the
    refreshed detail."""
    batch = _latest_batch(cycle, partner_id)
    if batch is None:
        raise ValueError('There is no generated batch to stage - generate the '
                         'documents first.')
    if batch.status != models.PayoutBatchStatus.GENERATED:
        raise ValueError('Only a generated batch can be staged (this one is %s).'
                         % models.PayoutBatchStatus(batch.status).label)
    # PAY-1 / AUD-P1-002: the LAST point at which a stale figure is still
    # ours. Past staging the guards treat the batch as final (regenerate_block
    # refuses, approvals.batch_lock_reason refuses) and the ledger settles the
    # stored net - so a divergence that walks through here is one nobody can
    # correct without a withdraw. Refused unconditionally: this is an OBSERVED
    # mismatch between two of our own numbers, not a policy preference.
    sheet = _sheet(cycle, partner_id)
    payable = sheet.payable
    try:
        plan = sheet.hold_plan()
    except ValueError:
        plan = None
    drift = batch_drift(batch, payable, plan)
    if drift is not None:
        raise ValueError(drift)
    # PAY-12: the signature gate. Checked here, AFTER drift (the harder stop
    # reports first) and BEFORE any write, so a refusal leaves the batch
    # exactly as it was. build_detail hides the Stage action for the same
    # reason, so this is a belt on the server rather than the only guard - but
    # the endpoint is reachable directly, so it is the one that counts.
    approval_block = _stage_approval_block(payable)
    if approval_block is not None:
        raise ValueError(approval_block)
    # s107 follow-on 45: an unconfirmed zero on the package is refused here
    # too, after the two harder stops and before any write.
    zero_block = _zero_stage_block(payable, plan)
    if zero_block is not None:
        raise ValueError(zero_block)
    before = {'status': batch.status}
    batch.status = models.PayoutBatchStatus.STAGED
    batch.save(update_fields=['status', 'updated_at'])
    _audit(actor, 'payout_batch_staged', batch, before=before,
           after={'status': batch.status, 'run_no': batch.run_no})
    return build_detail(cycle, partner_id, actor)


@transaction.atomic
def withdraw_batch(cycle, partner_id, actor=None):
    """Withdraw a STAGED batch back to GENERATED - the way OUT of the dead end
    the lifecycle guards would otherwise create.

    Staging was terminal: nothing moved a batch back, and there is no un-link
    action, so once regenerate_block refused a re-generate and
    approvals.batch_lock_reason refused an EDIT/REJECT, a record inside a
    staged batch could be neither corrected nor killed nor re-footed BY ANY
    ROUTE. Blocking a stop signal with no way to act on it is worse than the
    divergence it prevents; this is the door, and it is why blocking REJECT is
    defensible rather than a trap.

    It is a STATUS act, not a re-foot: no total moves, no document is
    re-rendered, no member is unlinked. Everything else unlocks by itself
    because both guards read batch_acted_on, which stops being true the moment
    the status leaves STAGED - there is no second switch to remember.

    LOUD ValueError (-> 400) when there is no batch, when it is not STAGED, or
    when a settlement fact is recorded against it: past a payment / TDS challan
    / GST deposit this is no longer a withdrawal but a finance decision about
    money that has already moved. Audited. Returns the refreshed detail.

    WHAT THE PLATFORM CANNOT KNOW (and therefore does not pretend to): staging
    dispatches nothing (seam (b)), so an advice leaves this building only when
    a human emails it. If that has happened, the partner is holding the old
    figures and withdrawing does not recall them - a corrected document has to
    be sent with an explanation. The UI says so at the point of the click; the
    server cannot detect it."""
    batch = _latest_batch_for_update(cycle, partner_id)
    if batch is None:
        raise ValueError('There is no batch to withdraw for this partner.')
    if batch.status != models.PayoutBatchStatus.STAGED:
        raise ValueError(
            'Only a staged batch can be withdrawn (this one is %s).'
            % models.PayoutBatchStatus(batch.status).label)
    settled = _ledger_settlement(batch)
    if settled is not None:
        raise ValueError(
            'This payout batch carries %s, so it cannot simply be withdrawn - '
            'the money (or a statutory deposit) has already moved on these '
            'figures. Correcting it from here is a finance decision, not a '
            'status change.' % settled)

    before = {'status': batch.status}
    batch.status = models.PayoutBatchStatus.GENERATED
    batch.save(update_fields=['status', 'updated_at'])
    _audit(actor, 'payout_batch_withdrawn', batch, before=before,
           after={'status': batch.status, 'run_no': batch.run_no,
                  'total_net_payable': _money(batch.total_net_payable)})
    return build_detail(cycle, partner_id, actor)


@transaction.atomic
def unlink_member(cycle, partner_id, record_id, reason, actor=None):
    """Take ONE record out of a GENERATED payout batch, audited.

    PAYOUT-UNLINK-1. A record linked to a batch is skipped by the
    calculation run (SKIP_BATCHED) and its base may not be corrected while
    that is true - so before this act, a footed record whose base was wrong
    had no route out at all: correcting was refused, re-generating re-linked
    it and re-footed the same stale figures, and withdraw is a STATUS act
    that unlinks nothing.

    LOUD at entry, in this order, each naming a way out that EXISTS:
      - no batch, or the record is not one of its members;
      - the batch has been ACTED ON (staged / sent / paid, or a ledger
        settlement recorded against it) - `batch_acted_on` is the single
        source for that clause, and the way out differs by state;
      - no reason given. The reason is RECORDED, never generated: an unlink
        with no stated why is a figure moving for reasons nobody can read.

    It does NOT re-foot the batch, on purpose. Removing a member leaves the
    stored totals covering a member the batch no longer has, and that is
    what `batch_drift` is for: it is surfaced on every screen and
    `stage_batch` refuses. Re-footing here would be the silent re-foot this
    module refuses to do anywhere else.
    """
    said = (reason or '').strip()
    batch = _latest_batch_for_update(cycle, partner_id)
    if batch is None:
        raise ValueError('There is no payout batch for this partner and '
                         'cycle, so there is nothing to unlink from.')
    record = (models.CommissionRecord.objects
              .select_for_update()
              .filter(pk=record_id, payout_batch=batch).first())
    if record is None:
        raise ValueError(
            'Record %s is not a member of payout batch %s. Only a member '
            'can be unlinked, and only from the batch it is actually in.'
            % (record_id, batch.pk))

    acted = batch_acted_on(batch)
    if acted is not None:
        if batch.status == models.PayoutBatchStatus.STAGED:
            way = ('Withdraw the batch back to Generated first - that is a '
                   'status act, no total moves and nothing is unlinked - '
                   'then unlink.')
        else:
            way = ('There is no route from here: this money has left the '
                   'building, and taking a member out of it would change '
                   'what a partner was already told they are owed. That is '
                   'a finance decision (a recovery or an adjustment), not a '
                   'membership edit.')
        raise ValueError(
            'Cannot unlink from this batch: %s. %s' % (acted, way))

    if not said:
        raise ValueError(
            'A reason is required to unlink a record from a footed batch - '
            'it is recorded on the audit row, never generated. Say what is '
            'wrong with this record (for example: the premium on the policy '
            'is wrong and has to be corrected before it can be paid).')

    before = {'record_id': record.pk, 'payout_batch_id': batch.pk,
              'batch_status': batch.status,
              'net_payable': _money(record.net_payable),
              'batch_total_net_payable': _money(batch.total_net_payable)}
    record.payout_batch = None
    record.save(update_fields=['payout_batch'])
    _audit(actor, 'payout_batch_member_unlinked', batch, before=before,
           after={'record_id': record.pk, 'payout_batch_id': None,
                  'reason': said,
                  # Said out loud on the row itself: the batch is now
                  # footed on a member it does not have, which batch_drift
                  # surfaces and stage_batch refuses until it is
                  # re-generated.
                  'batch_now_drifts': True,
                  'batch_total_net_payable': _money(
                      batch.total_net_payable)})
    return build_detail(cycle, partner_id, actor)


def unlink_block(batch):
    """Why no member of `batch` may be unlinked, or None when one may.
    Mirrors unlink_member's own refusals so a screen never offers a button
    that 400s (the withdraw_block precedent). None also when there is no
    batch - the affordance simply does not apply."""
    if batch is None:
        return None
    if batch.status == models.PayoutBatchStatus.DRAFT:
        return ('A draft batch has no members to unlink - nothing is footed '
                'yet.')
    acted = batch_acted_on(batch)
    if acted is None:
        return None
    if batch.status == models.PayoutBatchStatus.STAGED:
        return ('Cannot unlink from this batch: %s. Withdraw it back to '
                'Generated first.' % acted)
    return ('Cannot unlink from this batch: %s. Taking a member out of it '
            'would change what a partner was already told they are owed - '
            'that is a finance decision, not a membership edit.' % acted)


def withdraw_block(batch):
    """Why `batch` may NOT be withdrawn, or None when it may. Mirrors
    withdraw_batch's own refusals so the drawer never offers a button that
    400s. None also when there is nothing to withdraw (the affordance simply
    does not apply - can_withdraw carries that)."""
    if batch is None or batch.status != models.PayoutBatchStatus.STAGED:
        return None
    settled = _ledger_settlement(batch)
    if settled is None:
        return None
    return ('This batch carries %s, so it can no longer be withdrawn - '
            'correcting it from here is a finance decision.' % settled)


# ---------------------------------------------------------------------------
# Send log (staged batches - staged, never dispatched)
# ---------------------------------------------------------------------------

def send_log(cycle):
    """The staged batches for the cycle (the send log). Every row is STAGED and
    NOTHING is dispatched (seam (b)); the delivery target is who a future send
    WOULD reach."""
    batches = (models.PayoutBatch.objects
               .filter(month=cycle, status=models.PayoutBatchStatus.STAGED)
               .select_related('partner')
               .order_by('partner__name', 'run_no'))
    rows = []
    for b in batches:
        rows.append({
            'batch_id': b.id,
            'partner_id': b.partner_id,
            'partner': b.partner.name,
            'run_no': b.run_no,
            'net_payable': _money(b.total_net_payable),
            'adjustments': _money(b.total_adjustments),
            'recovered': _money(b.total_recovered),
            'amount_payable': _money(b.amount_payable),
            'recipient_emails': list(b.partner.emails or []),
            'recipient_hint': b.partner.name,
            'status_label': 'Staged',
            'dispatched': False,
            'staged_at': b.updated_at,
        })
    return {
        'cycle': cycle.strftime('%Y-%m'),
        'cycle_label': _cycle_label(cycle),
        'rows': rows,
        'dispatched': False,   # seam (b): no send path exists
    }
