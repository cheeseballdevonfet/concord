"""M5 - Approval workflow state machine (Sprint 4) + M10 audit capture.

The BRD sign-off chain (PROPOSAL section 6):

    Calculated record -> Operations -> Review -> Approve -> Release (Finance)

Per step an approver may APPROVE (advance), REJECT (kill), SEND_BACK (return to
the prior step for rework), or EDIT (correct data). Every action writes a per-
decision `Approval` row (with BEFORE/AFTER values for an EDIT) and a broad,
append-only `AuditLog` row - the complete, defensible history M10 requires.

SEAM POSTURE (this module touches NO sign-off seam):
  (a) BLESSED CALC LOGIC: never computes or recomputes a payout - engine.py is
      byte-identical. The ONE intersection is an EDIT that corrects a money
      field: that is a human maker-checker OVERRIDE of a single record, audited
      and loud - it is NOT a change to the engine's formula/config. It re-runs
      the GAP-S1c money-shape invariant so an edit can never persist an invalid
      money shape.
  (b) EXTERNAL SENDS: nothing leaves the platform. A routing decision now
      STAGES an M8 notification (notifications.emit) for the in-app feed - but
      there is NO dispatch path (no SMTP / send); email delivery is a future
      gated-sends sprint. Staging an in-app row crosses no send seam.
  (c) REAL COMMISSION DATA: operates on whatever records it is handed; the S4
      suite feeds it SYNTHETIC fixtures only (a money EDIT on REAL production
      data would itself be seam (c) - not exercised here).

NO SILENT WRONG PAYOUT extends to routing: a record never advances, pays, or
mutates on an unauthorized actor, an out-of-chain record, or an invalid edit -
every such case is a LOUD refusal, never a silent no-op.

SINGLE SOURCES imported, never redeclared: the chain ORDER is
`models.APPROVAL_CHAIN`; the decisions are `models.ApprovalDecision`; the steps
are `models.ApprovalStep`; the roles are `models.Role`. The step->role RBAC
policy (STEP_ROLE_POLICY) lives here as the single source the API gates on.

SEGREGATION OF DUTIES (DR-5, decision D-3 2026-07-20): on top of the role
gate, decide() enforces a SAME-ACTOR guard - the human who signed stage N
cannot also sign stage N+1 (distinct PERSON per consecutive APPROVE; the
governing signature is the LATEST prior-step APPROVE, so a send-back loop
supersedes older ones). The role map is unchanged and Admin is NOT exempt: a
DIFFERENT Admin may sign, Admin-universality stays a ROLE property, never an
identity bypass. prior_step_approval() is the single source; the queue
serializer mirrors it to the UI (prior_signer / same_actor_blocked).
"""
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from core import (cancellation_guard, engine, models, multi_year_base,
                  multi_year_guard, notifications, pa_guard, remark_guard, twin_premium_guard,
                  zero_premium_guard, zero_sweep)

# PAY-3: what an approver must type to sign off a payout of nothing that no
# rule explains. Single source - the refusal message quotes it, the API
# surfaces it and the UI's note field mirrors it; nobody redeclares the word.
ZERO_ACK_TOKEN = 'ZERO-CONFIRMED'

APPROVAL_CHAIN = models.APPROVAL_CHAIN
ApprovalStep = models.ApprovalStep
ApprovalDecision = models.ApprovalDecision
Role = models.Role


# ---------------------------------------------------------------------------
# RBAC: which role may act at which step (D2 - the 2-tier policy map).
# ---------------------------------------------------------------------------
# Steps are STAGES, not people. The 4 steps do not map 1:1 to the 4 roles, so
# this is an explicit policy: Operations owns the Operations + Review stages,
# Finance owns the Approve + Release stages; ADMIN is universal. Config-not-code
# SPIRIT - a future sprint can promote this to DB-backed config so finance tunes
# it without a release (and, if Rashi/Deepak get dedicated roles, that is a
# FULL-CHAIN change: a User.role choices migration + this map + tests). It is
# the SINGLE SOURCE the decision endpoint gates on - nothing else redeclares it.
STEP_ROLE_POLICY = {
    ApprovalStep.OPERATIONS: {Role.OPERATIONS},
    ApprovalStep.REVIEW: {Role.OPERATIONS},
    ApprovalStep.APPROVE: {Role.FINANCE},
    ApprovalStep.RELEASE: {Role.FINANCE},
}


# ---------------------------------------------------------------------------
# EDIT whitelist (D4). Money fields ARE editable as an audited maker-checker
# override; every other field (identity, workflow pointers, timestamps,
# recon-owned incoming_commission) is NOT touchable through an approval EDIT.
# ---------------------------------------------------------------------------
# The blessed-figure snapshots an approver may correct. Editing any of these is
# a money override: audited (Approval.before/after + AuditLog) and re-validated
# against the money-shape invariant. Kept in sync with the GAP-S1c DB
# constraint by _MONEY_SHAPE_FIELDS below.
_MONEY_SHAPE_FIELDS = (
    'rate_used', 'gross_referral', 'gst_amount',
    'final_referral', 'tds_pct', 'tds_amount', 'net_payable',
)
# hold_reason is a free-text note (non-money); everything else is off-limits.
EDITABLE_FIELDS = _MONEY_SHAPE_FIELDS + ('hold_reason',)

# AUD-E4-002: the EDIT value-sanity ceiling. A manually overridden rupee
# amount must be FINITE (Decimal happily coerces 'NaN'/'Infinity' text) and
# within +/- Rs 1 crore per record - generously above any single-record
# referral commission this platform prices, far below the DB's 10^12 field
# cap. tds_pct must lie in 0..100.
#
# SIGN, CORRECTED s98: this comment used to read "Sign is deliberately NOT
# bounded: a recovery/clawback correction can be legitimately negative", and
# that stopped being true in this same file when PAY-10 landed - `_amount`
# below REFUSES a negative outright, because the clawback flow that would give
# a negative meaning does not exist yet (GAP-S5a) and nothing downstream reads
# it as a recovery. The comment was left describing the old behaviour, which
# is worse than no comment: it invites the next reader to "restore" the
# negative arm that was deliberately closed. THIS CONSTANT IS A MAGNITUDE
# CEILING ONLY; the sign rule lives at the refusal, not here. GAP-S5a R1
# LANDED (D-61, s107 follow-on 35) and the "recovery marker" turned out to
# be a MODEL, not an edit flag: a recovery is its own audited row
# (core.models.Recovery) carrying the paid figures, never a negative typed
# into a record. So the negative arm on EDIT stays closed for good.
EDIT_MAX_ABS_AMOUNT = Decimal('10000000')


# ---------------------------------------------------------------------------
# Errors - the view maps NotAuthorized -> 403, every other ApprovalError -> 400.
# ---------------------------------------------------------------------------

# The run-site hold guards an APPROVE re-checks (s102 review). SAME ORDER as
# calc_runs._run_one applies them after the zero sweep; each is ONE predicate
# module with a flag_for(record) -> None | {'note': ...}. A new guard joins
# calc_runs AND this tuple (docs/PROPAGATION_MAP.md, run-site guards).
# In RUN ORDER (calc_runs._run_one, after the zero sweep) - the belt test
# pins it. GAP-S5a R1 / D-61 added cancellation_guard between multi-year and
# PA: a policy cancelled AFTER its record entered the chain is refused at
# APPROVE here, naming the cancellation; SEND BACK returns it to the run,
# which holds it. Recording a cancellation deliberately does NOT force-hold
# a mid-chain record (that would strand current_step) - this belt is how the
# chain learns of it. s107 follow-on 45 added the two PREMIUM guards at the
# head, in run order: a ZERO net premium (AUD-E1-002) and a cycle TWIN under
# another partner with a different premium (AUD-H2-002) - both hold for
# review at the run and are refused here on a record computed earlier.
RUN_SITE_GUARDS = (zero_premium_guard, twin_premium_guard, remark_guard,
                   multi_year_guard, cancellation_guard, pa_guard)


def _same_value(field, old, new):
    """The ONE reading of 'unchanged' for an edited field: money compares as
    Decimal (a stored 12.0000 IS a typed 12), text as text."""
    if field in _MONEY_SHAPE_FIELDS:
        if old is None or new is None:
            return old is None and new is None
        return Decimal(str(old)) == Decimal(str(new))
    return old == new


def _money_edits(record):
    """Every audited EDIT that changed a MONEY field, oldest first."""
    rows = [row for row in record.policy.approvals.all()
            if row.decision == ApprovalDecision.EDIT
            and any(f in (row.after_values or {})
                    for f in _MONEY_SHAPE_FIELDS)]
    rows.sort(key=lambda row: (row.timestamp, row.pk))
    return rows


def _latest_money_edit(record):
    rows = _money_edits(record)
    return rows[-1] if rows else None


def money_edit_for(record):
    """The audited EDIT(s) that set this record's MONEY, as the one verdict
    every surface renders - the chain row, the sheet chip, the queue marker,
    the review note, the drawer, the export. None when no EDIT touched a
    money field. s102 review (the UI lens): an edited 4% was shown as
    `4% - SME-2026-07`, i.e. as the grid's own figure, with the before/after
    in the history payload but rendered nowhere. Authored HERE so no screen
    words it differently; the UI never derives it.

    s102 follow-on 3: `before` is the PRE-OVERRIDE figure - what the record
    carried before the FIRST money edit (the grid's, or the engine's) - not
    the previous edit's value, so "was 11%" can never name another edit;
    `after` is what the latest edit left. And an override that no longer
    stands - the record was withdrawn from the chain and recomputed, so its
    figures are the engine's again - is NOT reported: the history keeps the
    rows, the verdict tells the truth about the figure on screen."""
    rows = _money_edits(record)
    if not rows:
        return None
    first_before, last_after = {}, {}
    for row in rows:
        before = row.before_values or {}
        after = row.after_values or {}
        for f in _MONEY_SHAPE_FIELDS:
            if f in after:
                first_before.setdefault(f, before.get(f))
                last_after[f] = after[f]
    for f, value in last_after.items():
        if not _same_value(f, getattr(record, f), value):
            return None                     # superseded by a recompute
    latest = rows[-1]
    changed = [f for f in _MONEY_SHAPE_FIELDS if f in last_after]
    who = ((latest.actor.get_full_name() or latest.actor.username)
           if latest.actor_id else 'System')
    step = models.ApprovalStep(latest.step).label if latest.step else ''
    labels = {'rate_used': 'rate %', 'net_payable': 'net payable',
              'gross_referral': 'gross', 'gst_amount': 'GST',
              'final_referral': 'final', 'tds_pct': 'TDS %',
              'tds_amount': 'TDS'}
    headline = [f for f in ('rate_used', 'net_payable') if f in last_after]
    parts = ['%s %s -> %s' % (labels[f], first_before.get(f, '-'),
                              last_after[f])
             for f in (headline or changed)]
    return {
        'actor': who,
        'step': step,
        'when': timezone.localtime(latest.timestamp).isoformat(),
        'comment': latest.comment,
        'before': {f: first_before.get(f) for f in changed},
        'after': {f: last_after[f] for f in changed},
        # The headline (who, where) is rendered by the surface; the note
        # carries the change and the reason, so the two never repeat.
        'note': ('%s. This is an audited maker-checker override, not the '
                 'grid\'s figure; the grid cell stands in the provenance '
                 'below. Reason: %s'
                 % ('; '.join(parts), latest.comment or '-')),
    }


# The five figures the formula produces from a rate (the money set less the
# two inputs, rate_used and tds_pct).
FORMULA_FIELDS = ('gross_referral', 'gst_amount', 'final_referral',
                  'tds_amount', 'net_payable')


def formula_set(record):
    """(the five FORMULA_FIELDS as the frozen formula's public
    compute_amounts gives them for this record's rate, None) - or (None,
    why they cannot be derived). The ONE derivation: figures_off_formula
    checks a record against it, and a rate-only EDIT is completed from it
    (RATE-EDIT-1), so what an edit writes and what APPROVE re-checks can
    never be two computations. The base follows the record's own
    motor_basis provenance, as the engine computed it."""
    policy = record.policy
    as_of = policy.issue_date or policy.start_date
    config = engine.resolve_config(as_of)
    if config.gst_pct is None or record.tds_pct is None:
        return None, ('no GST %% on record as of %s (or no TDS %% on the '
                      'record) - the figures cannot be re-derived' % as_of)
    base = policy.net_premium
    mb = (record.applied_rules or {}).get('motor_basis') or {}
    if mb.get('base_field') == 'od_amount':
        if policy.od_amount is None:
            return None, ('record priced on the OD base but the policy '
                          'carries no od_amount - the figures cannot be '
                          're-derived')
        base = policy.od_amount
    if base is None:
        return None, ('the policy carries no premium - the figures cannot '
                      'be re-derived')
    # MY-1 (2026-10-14): a multi-year policy confirmed to pay on its premium
    # divided by its term (core.multi_year_base) - the run site derives its
    # figures here too, so the belt and the run cannot disagree.
    term = multi_year_base.confirmed_term(policy)
    if term is not None:
        base = multi_year_base.divided(base, term)
    expected = engine.compute_amounts(
        net_premium=base, referral_rate=record.rate_used,
        tds_pct=record.tds_pct, gst_pct=config.gst_pct,
        gst_registered=policy.partner.gst_registered)
    return {f: expected[f] for f in FORMULA_FIELDS}, None


def figures_off_formula(record):
    """s102 follow-on 3 [FIGURES FOLLOW FROM THE RATE]. Re-derive the money
    set from the record's own inputs with the frozen formula's public
    compute_amounts and return every stored figure that differs, each as a
    sentence ('gross_referral stored X, formula Y') - [] when the set
    follows; a GST % missing from config as of the policy's date is itself
    one sentence (the engine HOLDs on the same gap). An EDIT may set any
    subset of the money fields, so a rate can be changed with the gross,
    GST, TDS and net left as the OLD rate computed them: a set that foots
    and reads as computed while no formula produced it. The engine's own
    output always follows (measured 2026-08-26: 40/40 live, 58/58 on the
    rehearsed cycle incl. both audited EDITs). Read-only; prices nothing.
    COUPLING (PROPAGATION_MAP): the base follows the record's OWN
    motor_basis provenance - taught the day the motor OD base was built
    (s107, the day this docstring's own warning named), so an od-base
    motor record re-derives from od_amount exactly as the engine computed
    it; everything else stays policy.net_premium."""
    if record.rate_used is None:
        return []
    expected, problem = formula_set(record)
    if expected is None:
        return [problem]
    off = []
    for field in FORMULA_FIELDS:
        stored = getattr(record, field)
        if stored is None or stored != expected[field]:
            off.append('%s stored %s, formula %s'
                       % (field, stored, expected[field]))
    return off


class ApprovalError(Exception):
    """A refused approval action (bad transition / invalid edit). -> HTTP 400."""


class NotAuthorized(ApprovalError):
    """The actor's role may not act at this step. -> HTTP 403."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _step_index(step):
    """Position of `step` in the canonical chain, or -1 if not a chain step."""
    for i, s in enumerate(APPROVAL_CHAIN):
        if s == step:
            return i
    return -1


def can_act(role, step):
    """True if `role` may act at `step`. ADMIN is universal; otherwise the role
    must be listed for the step in STEP_ROLE_POLICY."""
    if role == Role.ADMIN:
        return True
    return role in STEP_ROLE_POLICY.get(step, set())


def prior_step_approval(record):
    """DR-5 [D-3 SEGREGATION] single source: the GOVERNING sign-off of the
    stage immediately before `record.current_step` - the LATEST APPROVE
    Approval row at that prior step (a send-back loop supersedes older
    signatures; ties broken by pk = insertion order). None when the record is
    at the first step / not in the chain / has no recorded prior APPROVE
    (seeded or legacy data - the guard never fires on an unprovable claim).

    Consumed by decide()'s same-actor guard AND the approval-queue serializer
    (prior_signer / same_actor_blocked) - the UI mirrors this, never
    rederives it. Scans policy.approvals.all() in Python so a prefetched
    queryset (the queue view) serves it without extra queries."""
    idx = _step_index(record.current_step)
    if idx <= 0:
        return None
    prior_step = APPROVAL_CHAIN[idx - 1]
    governing = None
    for row in record.policy.approvals.all():
        if (row.step == prior_step
                and row.decision == ApprovalDecision.APPROVE
                and (governing is None
                     or (row.timestamp, row.pk)
                     > (governing.timestamp, governing.pk))):
            governing = row
    return governing


# ---------------------------------------------------------------------------
# The BATCHED-RECORD guard (SPRINT_PAYOUT_GUARDS slice 2)
# ---------------------------------------------------------------------------
# This module referenced payout_batch NOWHERE, while calc_runs.py SKIPS any
# record whose payout_batch_id is set precisely so money cannot move under a
# footed batch. So the audited EDIT money-override could rewrite a member of a
# batch that had already been staged, sent and paid - and nothing re-foots the
# batch, so it silently stopped adding up to its own members.
#
# The two decisions that change what a record is WORTH are guarded; the two
# that do not are deliberately left open:
#   EDIT      - changes the figures the batch was footed from.
#   REJECT    - removes the record from the payable scope after the batch
#               already paid it (the same clobber, from the other side).
#   APPROVE   - records a signature; the money does not move. Locking it would
#               strand an in-flight record in the chain forever.
#   SEND_BACK - returns the record for rework; the money does not move.
#
# A batch still DRAFT / GENERATED and unsettled does NOT lock anything: it can
# be re-generated to pick the correction up, which is the ordinary run-week
# loop. Locking there would leave a linked record with no correction route at
# all - there is no un-link action.
_BATCH_LOCKED_DECISIONS = (ApprovalDecision.EDIT, ApprovalDecision.REJECT)


def batch_lock_reason(record):
    """Why `record`'s money may no longer be changed - it belongs to a payout
    batch that has already been acted on - or None. The SINGLE SOURCE decide()
    refuses on and the approval-queue serializer mirrors (batch_locked /
    batch_locked_reason), so the UI never rederives the rule.

    The function-local import is BY DESIGN: approvals is a low-level module
    that serializers, views and users all import, while invoices sits above it
    (and pulls openpyxl in through the document builders) - a module-level
    dependency would invert that layering. Nothing is redeclared here:
    invoices.batch_acted_on is the exact clause the re-generate guard refuses
    on, so the two guards can never drift apart."""
    if record.payout_batch_id is None:
        return None
    from core.invoices import batch_acted_on
    acted = batch_acted_on(record.payout_batch)
    if acted is None:
        return None
    return (
        'This record is a member of a payout batch that has already been '
        'acted on (%s). Changing what it is worth now would leave that batch '
        'stating a different total from its own members, and nothing re-foots '
        'it - the correction would simply never reach the money. Resolve the '
        'batch first; a supplementary run is a finance decision, not '
        'something this guard may assume.' % acted)


def _jsonable(value):
    """JSON-safe scalar for the before/after snapshots (Decimal -> str keeps
    exact paise; other scalars pass through). Edited fields are only Decimals or
    text, so this is sufficient - no dates/objects reach here."""
    if isinstance(value, Decimal):
        return str(value)
    return value


def _validate_money_shape(record):
    """Re-run the GAP-S1c invariant in code so an EDIT can never PERSIST an
    invalid money shape (loud ValueError here beats a raw DB IntegrityError).
    The DB CheckConstraint remains the ultimate backstop. Mirrors
    MONEY_REQUIRED_STATUSES + the constraint's field set."""
    if record.status in models.MONEY_REQUIRED_STATUSES:
        missing = [f for f in _MONEY_SHAPE_FIELDS
                   if getattr(record, f) is None]
        if missing:
            raise ApprovalError(
                'edit would leave a %s record without a complete money set '
                '(missing: %s) - blocked by the GAP-S1c invariant.'
                % (record.status, ', '.join(missing)))


def _coerce_edit(field, value):
    """Coerce a raw edit value (JSON strings / numbers) to the field's type
    AND value-sanity-check it (AUD-E4-002). Money fields -> Decimal (None
    allowed, and then caught by the money-shape check for a CALCULATED
    record); non-finite or absurd-magnitude values are a LOUD refusal
    (previously Decimal('NaN')/'Infinity' and any magnitude persisted and
    flowed straight into the batch/documents); hold_reason -> str."""
    if field in _MONEY_SHAPE_FIELDS:
        if value is None:
            return None
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            raise ApprovalError('field %r: %r is not a valid amount.'
                                % (field, value))
        if not amount.is_finite():
            raise ApprovalError(
                'field %r: %r is not a finite amount - NaN/Infinity are '
                'not storable money.' % (field, value))
        if field == 'tds_pct':
            if amount < 0 or amount > 100:
                raise ApprovalError(
                    'field %r: %s is outside 0..100 - a TDS percentage '
                    'must be a real percentage.' % (field, amount))
        elif abs(amount) > EDIT_MAX_ABS_AMOUNT:
            raise ApprovalError(
                'field %r: %s exceeds the Rs 1 crore per-record override '
                'ceiling (EDIT_MAX_ABS_AMOUNT) - refusing an absurd '
                'magnitude.' % (field, amount))
        # PAY-10 / AUD-P1-004: THE NEGATIVE ARM, closed. The magnitude belt
        # landed in s93; a NEGATIVE amount still persisted "by design", for a
        # CLAWBACK FLOW THAT DOES NOT EXIST (GAP-S5a). It is not theoretical:
        # the audit drove a partner total to -40,968.41 with one edit, and
        # the only thing that stopped it reaching a document was a drift
        # error that named no record. A minus sign INVERTS a partner's total.
        #
        # So the exemption is refused OUTRIGHT. GAP-S5a R1 landed (D-61) and
        # settled HOW a reversal is expressed: as a Recovery row of its own -
        # a cancellation recorded with its source, the paid figures copied
        # onto it, audited, netted or settled in its own lifecycle. A minus
        # sign typed into a record was never going to carry that provenance,
        # so the edit arm stays closed permanently rather than "until".
        elif amount < 0:
            raise ApprovalError(
                'field %r: %s is NEGATIVE. A negative figure reverses what a '
                'partner is owed, and a reversal is never an edit: it is a '
                'cancellation recorded on the policy (Recoveries, GAP-S5a / '
                'D-61), which holds an unpaid record or opens a recovery of '
                'what was paid, with its source and its own audit trail. '
                'Refused. To stop a payout, REJECT the record or record the '
                'cancellation; to correct a figure, edit it to its correct '
                'POSITIVE value.' % (field, amount))
        return amount
    return '' if value is None else str(value)


# ---------------------------------------------------------------------------
# Enqueue: a CALCULATED record enters the chain at the first step.
# ---------------------------------------------------------------------------

def _lock_and_refresh(record):
    """AUD-E5-003 (s93): take a row lock on `record` and refresh it IN PLACE,
    so every guard below reads the database's truth rather than the caller's
    copy. Must be called inside the transaction.

    WHY BOTH HALVES MATTER, because they close different holes:

      * THE RE-READ closes a plain check-then-act bug that needs no concurrency
        at all. The view fetches the record OUTSIDE this transaction and hands
        it in; by the time a guard reads `record.status`, that copy can already
        be wrong. Observed shape (now pinned RED->GREEN in
        tests_approvals.ConcurrentDecisionTests): a record REJECTED after the
        caller read it still passed the CALCULATED check, and APPROVE saves
        only update_fields=['current_step', ...] - leaving a REJECTED record
        sitting on a non-empty step, back in the approval queue.

      * THE LOCK makes that re-read atomic against a genuine second request.
        It is a SILENT NO-OP on local SQLite (has_select_for_update=False) and
        real only on the hosted Postgres - which is exactly where four humans
        share one approval queue. Do not read the local green suite as proof of
        concurrency safety; tests_approvals pins that limitation deliberately.

    Refreshing IN PLACE (rather than returning a new instance) is deliberate:
    callers - the views and much of the suite - hold this object and read it
    after the call, so rebinding would leave them looking at stale state, which
    is the very bug being fixed.
    """
    if record.pk is None:
        raise ApprovalError(
            'an unsaved commission record cannot enter or move through the '
            'approval chain.')
    try:
        record.refresh_from_db(
            from_queryset=(models.CommissionRecord.objects
                           .select_for_update()
                           .select_related('policy')))
    except models.CommissionRecord.DoesNotExist:
        raise ApprovalError(
            'commission record %s no longer exists - it was removed while '
            'this decision was being made.' % record.pk)


@transaction.atomic
def enqueue(record, actor=None):
    """Place a freshly CALCULATED record into the approval chain at
    APPROVAL_CHAIN[0]. Refuses anything that is not an approvable payable:

      - HOLD  : NULL money, held upstream - not an approvable record.
      - REJECTED / APPROVED : terminal - cannot re-enter the chain.
      - already in the chain (current_step set) : refuse a double-enqueue.
      - actor whose role may not act at the FIRST step : NotAuthorized (a HUMAN
        submit is a workflow mutation, so it is gated like a decision; a
        system-initiated enqueue passes actor=None and is exempt).

    Writes an AuditLog row (actor may be None = system-initiated). Returns the
    record."""
    _lock_and_refresh(record)
    if record.status != models.CommissionStatus.CALCULATED:
        raise ApprovalError(
            'only a CALCULATED record can enter the approval chain '
            '(record %s is %s).' % (record.pk, record.status))
    if record.current_step:
        raise ApprovalError(
            'record %s is already in the chain at step %s.'
            % (record.pk, record.current_step))
    if actor is not None and not can_act(getattr(actor, 'role', None),
                                         APPROVAL_CHAIN[0]):
        raise NotAuthorized(
            'role %r may not enqueue a record into the approval chain '
            '(first step %s).'
            % (getattr(actor, 'role', None), APPROVAL_CHAIN[0]))

    before = {'status': record.status, 'current_step': record.current_step}
    record.current_step = APPROVAL_CHAIN[0]
    record.save(update_fields=['current_step', 'updated_at'])
    _audit(actor, 'approval_enqueue', record, before,
           {'status': record.status, 'current_step': record.current_step})
    return record


# ---------------------------------------------------------------------------
# Decide: the single entry point for APPROVE / REJECT / SEND_BACK / EDIT.
# ---------------------------------------------------------------------------

@transaction.atomic
def decide(record, actor, decision, comment='', edits=None):
    """Apply one approval decision to `record` by `actor`.

    Validates (in order, each a LOUD refusal): the record is in the chain and
    still CALCULATED; the actor's role may act at the current step
    (STEP_ROLE_POLICY, D2); for an APPROVE, the actor is not the human whose
    sign-off moved the record here (the DR-5/D-3 same-actor guard - a
    distinct PERSON per consecutive sign-off, Admin not exempt). Then applies
    the decision:

      APPROVE   - advance to the next step; the final step's APPROVE sets
                  status=APPROVED and clears current_step (terminal).
      REJECT    - status=REJECTED, current_step cleared (terminal, GAP-S4a).
      SEND_BACK - move to the prior step. At the FIRST step (s102 follow-on
                  3) it WITHDRAWS the record from the chain: current_step is
                  cleared, the status stays CALCULATED, and the next
                  calculation run recomputes it from the settled data (an
                  EDIT is replaced by that recompute - the point: a fact is
                  settled in data, not by hand). Before this the belts could
                  refuse an in-chain record with no way out: run_cycle skips
                  in-chain records, REJECT is terminal, nothing un-rejects.
      EDIT      - apply `edits` (a {field: value} dict over EDITABLE_FIELDS) as
                  an audited maker-checker override; re-validate the money
                  shape; the step does NOT advance (a correction, not a
                  sign-off). A money edit does NOT touch engine.py (seam a).
                  REQUIRES a non-empty `comment` (DR-2 [OVERRIDE]): a money
                  override must state WHY - refused LOUDLY before anything is
                  applied, and the reason is recorded on the AuditLog row
                  (with the before/after amounts, actor and timestamp) so the
                  compliance trail is self-contained.

    Writes the per-decision Approval row (before/after populated for EDIT) and a
    broad AuditLog row. Returns (record, approval)."""
    # AUD-E5-003: lock + re-read BEFORE the first guard reads any state. Every
    # check below - chain membership, status, RBAC, the same-actor guard, the
    # batch lock - is only as good as the row it reads.
    _lock_and_refresh(record)
    step = record.current_step
    if not step or _step_index(step) < 0:
        raise ApprovalError(
            'record %s is not in the approval chain (enqueue it first).'
            % record.pk)
    if record.status != models.CommissionStatus.CALCULATED:
        raise ApprovalError(
            'record %s is %s, not an in-flight CALCULATED record - no '
            'decision can be applied.' % (record.pk, record.status))
    if decision not in ApprovalDecision.values:
        raise ApprovalError('unknown decision %r.' % (decision,))

    actor_role = getattr(actor, 'role', None)
    if not can_act(actor_role, step):
        raise NotAuthorized(
            'role %r may not act at step %s (record %s).'
            % (actor_role, step, record.pk))

    # DR-5 [D-3 SEGREGATION]: the human who signed stage N cannot sign stage
    # N+1 - a distinct PERSON per consecutive sign-off. An IDENTITY guard on
    # APPROVE only (REJECT/SEND_BACK/EDIT stop, return, or correct - they
    # never advance money); the role map is unchanged and Admin is NOT
    # exempt (a DIFFERENT Admin may sign - universality stays a ROLE
    # property, never an identity bypass). Refusals are LOUD 403s, no write.
    if decision == ApprovalDecision.APPROVE:
        governing = prior_step_approval(record)
        if (governing is not None and getattr(actor, 'pk', None) is not None
                and governing.actor_id == actor.pk):
            raise NotAuthorized(
                'segregation of duties (DR-5/D-3): you signed the %s step '
                'for record %s - a DIFFERENT PERSON must sign %s (Admin is '
                'not exempt).'
                % (_step_label(governing.step), record.pk,
                   _step_label(step)))

    # s102 follow-on 3 [A SECOND PAIR OF EYES ON AN OVERRIDE]: the person who
    # last EDITed the money cannot be the one whose APPROVE makes it final.
    # At an intermediate step the next signer sees the EDITED marker and
    # checks it; at the LAST step nobody follows, so an approver who edits
    # and then signs would pay a figure only its author ever saw (the
    # lifecycle lens walked exactly that: EDIT then APPROVE at the release
    # step by one account -> APPROVED). Refused LOUDLY, nothing written; a
    # DIFFERENT final-step signer may approve, or the author may edit back.
    if (decision == ApprovalDecision.APPROVE
            and _step_index(step) == len(APPROVAL_CHAIN) - 1):
        latest = _latest_money_edit(record)
        if (latest is not None and getattr(actor, 'pk', None) is not None
                and latest.actor_id == actor.pk):
            raise NotAuthorized(
                'a money override needs a second pair of eyes: you EDITed '
                'the figures of record %s (at %s) - the final sign-off must '
                'come from a DIFFERENT person, or edit it back first.'
                % (record.pk, _step_label(latest.step)))

    # SLICE 2 [BATCHED-RECORD GUARD]: a decision that changes what this record
    # is WORTH cannot be applied once its payout batch has left the building.
    # Checked after RBAC (so a wrong role still reads as a 403) and BEFORE the
    # EDIT-reason check - being locked is the more fundamental refusal, and
    # telling someone to supply a reason for an edit that can never land would
    # waste their time on the day it matters.
    if decision in _BATCH_LOCKED_DECISIONS:
        locked = batch_lock_reason(record)
        if locked is not None:
            raise ApprovalError(locked)

    # PAY-3 / AUD-P1-003 [THE SILENT ZERO]: an APPROVE on a record that pays
    # NOTHING for no recorded reason needs the acknowledgement typed out.
    #
    # calc_runs now routes such a record to HOLD, and a HOLD cannot enter this
    # function at all - so on a freshly computed cycle this never fires. It is
    # the BELT for the records that rule cannot reach: anything already
    # CALCULATED before s97, and anything an audited EDIT override drives to
    # zero after the fact. The audit watched a Rs 0.00 record on Rs 34,489 of
    # premium collect four distinct sign-offs; nothing in this chain looked at
    # what it was worth.
    #
    # The token is deliberately unpronounceable-by-accident: a bare "ok" in
    # the comment box must not be able to clear it, and what clears it is then
    # quoted verbatim on the Approval row and the audit row.
    if decision == ApprovalDecision.APPROVE:
        zero_flag = zero_sweep.flag_for(record)
        if (zero_flag is not None and not zero_flag['explained']
                and ZERO_ACK_TOKEN not in (comment or '').upper()):
            raise ApprovalError(
                'record %s pays NOTHING and no rule explains it: %s Approving '
                'it would freeze a zero payout against a real premium. If '
                'finance has confirmed the zero, say so in the comment and '
                'include the token %s; the comment is recorded verbatim on '
                'the approval and the audit row.'
                % (record.pk, zero_flag['note'], ZERO_ACK_TOKEN))

    # s102 review [RUN-SITE GUARDS AT THE GATE]: the run-site holds
    # (RUN_SITE_GUARDS above - six since s107 follow-on 45) fire only when a calc
    # run touches the record. A record CALCULATED before a guard existed, or
    # never recomputed since, would collect its sign-offs with nothing to
    # look at - the exact gap the zero belt above closes for zeros. So an
    # APPROVE re-runs every guard predicate on the record as it is NOW and
    # refuses with the guard's own note. No acknowledgement token: each of
    # these is a FACT to settle (the Fire line, the multi-year base, the PA
    # row), not a figure to accept - settle it, recompute, then approve.
    # REJECT / SEND_BACK / EDIT are never blocked: they stop, return or
    # correct; they never advance money.
    if decision == ApprovalDecision.APPROVE:
        for guard in RUN_SITE_GUARDS:
            flag = guard.flag_for(record)
            if flag is not None:
                raise ApprovalError(
                    'record %s cannot be approved as it stands: %s This '
                    'record was computed before that check existed (or '
                    'edited since) - settle the fact, then SEND BACK from '
                    'the first step (the record leaves the chain and the '
                    'next calculation run recomputes it), then approve.'
                    % (record.pk, flag['note']))

    # s102 follow-on 3 [FIGURES FOLLOW FROM THE RATE]: an EDITED record is
    # re-derived with the frozen formula on its own inputs and refused when
    # any stored figure differs (figures_off_formula). The engine's output
    # is trusted by construction; the human path is the one checked. A rate
    # edited on its own, a net edited on its own, a set typed to foot -
    # none can be signed off. Hold-side: it can refuse, never price.
    if (decision == ApprovalDecision.APPROVE
            and _latest_money_edit(record) is not None):
        off = figures_off_formula(record)
        if off:
            raise ApprovalError(
                'record %s carries EDITED figures that do not follow from '
                'its rate %s%% by the blessed formula: %s. An override sets '
                'the rate AND the money set the formula gives at that rate '
                '(as the audited July overrides do) - edit the full set, '
                'then approve.'
                % (record.pk, record.rate_used, '; '.join(off)))

    # DR-2 [OVERRIDE]: a money override without a stated reason is refused at
    # entry (after RBAC so a deny stays a 403). The UI's note field mirrors
    # this; the SERVER is the enforcement point.
    reason = (comment or '').strip()
    if decision == ApprovalDecision.EDIT and not reason:
        raise ApprovalError(
            'EDIT requires a non-empty reason (comment) - a money override '
            'must record WHY it was made (record %s).' % record.pk)

    before_state = {'status': record.status, 'current_step': step}
    before_values = None
    after_values = None
    changed_fields = ['current_step', 'updated_at']

    if decision == ApprovalDecision.EDIT:
        before_values, after_values, edited = _apply_edit(record, edits)
        changed_fields = list(edited) + ['updated_at']
        # current_step unchanged: an EDIT corrects data, it does not sign off.

    elif decision == ApprovalDecision.APPROVE:
        idx = _step_index(step)
        if idx == len(APPROVAL_CHAIN) - 1:
            record.status = models.CommissionStatus.APPROVED
            record.current_step = ''
            changed_fields = ['status', 'current_step', 'updated_at']
        else:
            record.current_step = APPROVAL_CHAIN[idx + 1]

    elif decision == ApprovalDecision.REJECT:
        record.status = models.CommissionStatus.REJECTED
        record.current_step = ''
        changed_fields = ['status', 'current_step', 'updated_at']

    elif decision == ApprovalDecision.SEND_BACK:
        idx = _step_index(step)
        if idx == 0:
            # [WITHDRAW TO THE ENGINE] - see the docstring. What precedes the
            # first human step is the calculation run.
            record.current_step = ''
        else:
            record.current_step = APPROVAL_CHAIN[idx - 1]

    record.save(update_fields=changed_fields)

    approval = models.Approval.objects.create(
        policy=record.policy, step=step, actor=actor, decision=decision,
        comment=comment or '', before_values=before_values,
        after_values=after_values)

    after_state = {'status': record.status, 'current_step': record.current_step}
    audit_before = dict(before_state)
    audit_after = dict(after_state)
    if before_values is not None:
        audit_before['fields'] = before_values
        audit_after['fields'] = after_values
        # The override's WHY lives on the audit row itself (DR-2 [OVERRIDE]):
        # amounts + actor + timestamp + reason in ONE self-contained record.
        audit_after['reason'] = reason
    _audit(actor, 'approval_%s' % decision.lower(), record,
           audit_before, audit_after)

    # M8 (U-8): STAGE an in-app notification for the routing decision. STAGED
    # only - no dispatch path exists (seam (b)). An EDIT is a data correction,
    # not a routing event, so it stages nothing (the AuditLog row is its record).
    _notify_decision(record, actor, decision, step)

    return record, approval


def _notify_decision(record, actor, decision, prior_step):
    """STAGE the M8 notification for one routing decision (called after the
    record's new state is saved). EDIT stages nothing. Deep-links the feed row to
    the record's payout drawer; `recipient_hint` names who a future send would
    reach (staged, never sent - seam (b))."""
    if decision == ApprovalDecision.EDIT:
        return
    policy_no = record.policy.policy_no
    common = dict(commission_record=record, entity_type='CommissionRecord',
                  entity_id=record.pk, actor=actor)
    if decision == ApprovalDecision.REJECT:
        notifications.emit(
            models.NotificationKind.APPROVAL_REJECTED,
            'Record %s rejected' % policy_no,
            body='%s was rejected in the approval chain and will not be paid.'
                 % policy_no,
            severity=models.NotificationSeverity.WARNING,
            recipient_hint='Operations', **common)
    elif decision == ApprovalDecision.SEND_BACK:
        if not record.current_step:        # withdrawn from the first step
            notifications.emit(
                models.NotificationKind.APPROVAL_SENT_BACK,
                'Record %s withdrawn to recalculation' % policy_no,
                body='%s left the approval chain; the next calculation run '
                     'recomputes it from the settled data.' % policy_no,
                recipient_hint='Returned: calculation', **common)
        else:
            prev_label = _step_label(record.current_step)
            notifications.emit(
                models.NotificationKind.APPROVAL_SENT_BACK,
                'Record %s sent back to %s' % (policy_no, prev_label),
                body='%s was returned to the %s step for rework.'
                     % (policy_no, prev_label),
                recipient_hint='Returned: %s' % prev_label, **common)
    elif decision == ApprovalDecision.APPROVE:
        if record.current_step:            # advanced to the next step
            next_label = _step_label(record.current_step)
            notifications.emit(
                models.NotificationKind.APPROVAL_ADVANCED,
                'Record %s advanced to %s' % (policy_no, next_label),
                body='%s cleared %s and now awaits the %s step.'
                     % (policy_no, _step_label(prior_step), next_label),
                recipient_hint='Next: %s' % next_label, **common)
        else:                              # final step approved (terminal)
            notifications.emit(
                models.NotificationKind.APPROVAL_APPROVED,
                'Record %s approved' % policy_no,
                body='%s cleared the final approval step and is ready for '
                     'payout processing.' % policy_no,
                recipient_hint='Finance', **common)


def _step_label(step):
    """The human label for an ApprovalStep code ('' -> ''), single-sourced from
    the model's choices."""
    if not step:
        return ''
    try:
        return models.ApprovalStep(step).label
    except ValueError:
        return step


def _apply_edit(record, edits):
    """Apply an EDIT's field changes to `record` in memory, returning
    (before_values, after_values, edited_field_names). Refuses an empty edit or
    any field outside EDITABLE_FIELDS, then re-validates the money shape."""
    if not edits or not isinstance(edits, dict):
        raise ApprovalError('EDIT requires a non-empty {field: value} map.')
    bad = [f for f in edits if f not in EDITABLE_FIELDS]
    if bad:
        raise ApprovalError(
            'field(s) not editable via an approval EDIT: %s (allowed: %s).'
            % (', '.join(sorted(bad)), ', '.join(EDITABLE_FIELDS)))

    before_values = {}
    after_values = {}
    edited = []
    for field, raw in edits.items():
        old = getattr(record, field)
        new = _coerce_edit(field, raw)
        # s102 follow-on 3: a value equal to what the record carries is not
        # an edit - it must not mark the record EDITED, and an EDIT that
        # changes nothing is refused (a 12 -> 12 "override" marked a
        # record as overridden forever).
        if _same_value(field, old, new):
            continue
        before_values[field] = _jsonable(old)
        after_values[field] = _jsonable(new)
        setattr(record, field, new)
        edited.append(field)
    if not edited:
        raise ApprovalError(
            'EDIT changes nothing - every value equals what record %s '
            'already carries.' % record.pk)

    # RATE-EDIT-1 (2026-10-12): an EDIT whose only money change is the RATE
    # means "pay this record at this rate" (finance, per policy: D-38,
    # D-87). The other five figures are then written from the formula on
    # the record's own inputs - not typed. Before this such an EDIT was
    # saved with the old rate's figures under the new rate and could never
    # be approved (the figures-follow-the-rate belt), so each of these
    # exceptions needed a developer script. An EDIT that names any other
    # money figure is applied exactly as typed, as before - and so is a
    # rate whose figures cannot be derived (no GST % or TDS % on record):
    # that one still stops at APPROVE, in the belt's own words.
    if [f for f in edited if f != 'hold_reason'] == ['rate_used']:
        expected, _problem = formula_set(record)
        for field in (FORMULA_FIELDS if expected is not None else ()):
            old = getattr(record, field)
            if old == expected[field]:
                continue
            before_values[field] = _jsonable(old)
            after_values[field] = _jsonable(expected[field])
            setattr(record, field, expected[field])
            edited.append(field)

    _validate_money_shape(record)
    return before_values, after_values, edited


def _audit(actor, action, record, before, after):
    """Append one M10 AuditLog row for a record-level approval event. actor may
    be None (system-initiated). AuditLog is append-only (model layer enforces
    it); this only ever inserts."""
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=action, entity_type='CommissionRecord',
        entity_id=str(record.pk), before_values=before, after_values=after)


# ---------------------------------------------------------------------------
# Queues + history (read surfaces the DRF views project).
# ---------------------------------------------------------------------------

def queue_for_step(step):
    """CommissionRecords awaiting action at `step`: still CALCULATED and pointed
    at this step. The per-step work queue."""
    return (models.CommissionRecord.objects
            .filter(status=models.CommissionStatus.CALCULATED,
                    current_step=step)
            # payout_batch joined for the slice-2 batch_locked mirror (the
            # serializer reads it per row - without this it is an N+1).
            .select_related('policy', 'policy__partner', 'payout_batch')
            .order_by('policy__partner__name', 'policy__policy_no'))


def history_for_record(record):
    """The record's full approval history (its policy's Approval rows, oldest
    first - Approval.Meta already orders by timestamp)."""
    return record.policy.approvals.select_related('actor').all()


def overview(user):
    """Read-only snapshot of the approval chain for `user`: the four steps with
    their in-flight counts + which steps THIS user may act on (STEP_ROLE_POLICY /
    can_act - imported, never redeclared). Counts REUSE queue_for_step (the exact
    single source the per-step queue endpoint serves), so an overview count can
    never drift from the queue the user then opens. The queue is work-to-do, so
    the counts are GLOBAL / cross-cycle (matching the backend queue, which is not
    cycle-filtered). A terminal APPROVED / REJECTED record has current_step
    cleared, so it drops out of every count. Recomputes NO money; no write.

    GAP-DR5a [D-3 SEGREGATION]: each entry also carries `blocked_for_me` -
    of the records at the step, how many would refuse THIS user's APPROVE
    under the DR-5 same-actor guard. Derived record-by-record via
    prior_step_approval (the exact single source decide() gates on and the
    queue serializer mirrors), so the aggregate can never drift from the
    per-row verdicts. Counted ONLY where the user may act (actionable_by_me
    with a saved pk): a step the ROLE gate already excludes reports 0 -
    an identity count there would be noise, not information. The first
    chain step has no prior stage, so it is always 0 (no fetch needed).
    Blocked records still count in `count`: they remain this step's work
    (send back / reject / edit stay open) - only the APPROVE needs a
    different person."""
    role = getattr(user, 'role', None)
    chain = []
    my_steps = []
    total = 0
    for step in APPROVAL_CHAIN:
        mine = can_act(role, step)
        blocked = 0
        if (mine and getattr(user, 'pk', None) is not None
                and _step_index(step) > 0):
            # Fetch the step's records WITH their approval rows prefetched
            # (prior_step_approval scans them in Python - flat queries at
            # any queue length; only actor_id is read, no actor join).
            records = list(queue_for_step(step)
                           .prefetch_related('policy__approvals'))
            n = len(records)
            for rec in records:
                governing = prior_step_approval(rec)
                if governing is not None and governing.actor_id == user.pk:
                    blocked += 1
        else:
            n = queue_for_step(step).count()
        total += n
        if mine:
            my_steps.append(step)
        chain.append({
            'step': step,
            'step_label': ApprovalStep(step).label,
            'count': n,
            'blocked_for_me': blocked,
            'actionable_by_me': mine,
            # The role(s) that OWN this step, from STEP_ROLE_POLICY (the single
            # source) - so the UI can say "awaiting Operations" for a step it
            # cannot action WITHOUT re-declaring the policy client-side. ADMIN is
            # universal (not a per-step owner) and is intentionally not listed.
            'roles': sorted(Role(r).label
                            for r in STEP_ROLE_POLICY.get(step, set())),
        })
    role_label = (Role(role).label if role in Role.values else (role or ''))
    return {
        'chain': chain,
        'me': {'role': role, 'role_label': role_label},
        'my_steps': my_steps,
        'total_in_flight': total,
    }
