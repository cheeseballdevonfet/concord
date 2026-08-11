"""s64 RUN-SITE S-4: the PRODUCTION calculation run (the DR-2 calc-run site).

Until this module, nothing in production ever persisted a CommissionRecord:
engine.record_commission had exactly one non-test caller (the dev seed), so
"Referral Calculation Execution" was an audited event with no site. This is
that site - a cycle-scoped sweep that calls the BLESSED engine per policy and
records ONE audit row describing what the run did.

SEAM (a) - UNTOUCHED. This module calls engine.record_commission and imports
NOTHING else from engine; it never re-implements a formula, never rounds, never
reads a rate. The engine's compute region stays md5-frozen and byte-identical
(an import-surface test pins the rule).

THE CLOBBER PROBLEM (why this is not a for-loop over record_commission).
engine.record_commission is a bare update_or_create keyed on policy: it rewrites
status + every money field + provenance, and does NOT touch current_step,
payout_batch or incoming_commission. Run it blindly over a cycle and it will:
  - reset an APPROVED record to CALCULATED/HOLD with its signed-off money
    rewritten - and because approvals.enqueue only checks
    "CALCULATED + blank step", that record becomes re-enqueueable from scratch:
    the entire sign-off silently destroyed;
  - resurrect a REJECTED record an approver deliberately killed;
  - overwrite an audited EDIT money override on a mid-chain record, and if the
    recompute now HOLDs, strand current_step on a non-CALCULATED record;
  - change a payout-batch member's money under already-footed batch totals;
  - change an outgoing figure a ReconciliationItem already matched against.
So the run GUARDS every one of those states and SKIPS with a counted reason.

Guards are checked INSIDE a per-policy row lock, immediately before the write -
not at scan time. A scan-time-only check is a check-then-act race: approvals
.decide / enqueue / invoices.generate_batch each commit in their own
transaction and could land between the scan and the write, so the run would
clobber exactly the state the guard exists to protect. One short transaction
per policy (not one long one for the cycle) also keeps a concurrent approval
decision from blocking behind the whole sweep.

RECON, PRECISELY. A record whose reconciliation item is MATCHED, or whose
payout hold a human RELEASED, carries human-verified evidence - never
recomputed. A record whose only items are MISMATCH / NOT_FOUND / PENDING and
unreleased IS recomputed and counted `recon_stale`: reconcile_run writes an
item for every scoped record including NOT_FOUND, so a blanket "any item"
skip would be a one-way ratchet - after the first reconciliation nothing in
the cycle could ever be fixed and recomputed again, which is exactly the
fix-mapping -> recompute -> re-reconcile loop this sprint exists to enable.
The stale count is surfaced LOUDLY so the operator re-runs reconciliation.

NO AUTO-ENQUEUE: a freshly CALCULATED record is NOT pushed into the approval
chain. Submission stays a human act on the Approvals screen (the seed
command's auto-advance is demo fixture behaviour, not policy).
"""
from dataclasses import dataclass, field

from django.db import transaction

from core import engine, models

# ---------------------------------------------------------------------------
# Single-source role gate (server-enforced at the view; the UI + the
# permissions matrix mirror it). Running the calculation MINTS the money
# figures every downstream screen shows - the same sensitivity tier as
# invoice generation and reconciliation release: Finance / Admin.
# ---------------------------------------------------------------------------
CALC_RUN_ROLES = (models.Role.FINANCE, models.Role.ADMIN)

CALC_RUN_AUDIT_ACTION = 'calc_run_executed'

# Skip reasons (stable keys - the UI words them, never re-derives them).
SKIP_APPROVED = 'approved'
SKIP_REJECTED = 'rejected'
SKIP_IN_CHAIN = 'in_chain'
SKIP_BATCHED = 'batched'
SKIP_RECON_VERIFIED = 'recon_verified'
# s91: the partner is marked NON-PAYABLE (Partner.is_payable=False). Unlike
# every other reason here, this one is NOT about the record's state - it is
# about WHOSE book the policy is. It is checked FIRST and it is the only
# reason that applies to a policy with no commission record at all, which is
# exactly the case that was unguarded: the client's own in-house rows arrive
# fresh each cycle with nothing yet computed, so every record-state guard
# below waved them straight through to the engine.
SKIP_NON_PAYABLE = 'non_payable_partner'
SKIP_REASONS = (SKIP_APPROVED, SKIP_REJECTED, SKIP_IN_CHAIN, SKIP_BATCHED,
                SKIP_RECON_VERIFIED, SKIP_NON_PAYABLE)

# How many policy ids to carry per skip reason in the summary (the audit row
# and the API payload stay bounded; the full set is always re-derivable).
ID_SAMPLE_CAP = 20


def can_run_calc(user):
    """True if `user` may trigger a calculation run (Finance / Admin)."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in CALC_RUN_ROLES)


@dataclass
class RunSummary:
    """What one run actually did. Every number is a Python count over what
    happened, never an estimate made before the sweep."""
    cycle: str
    scope: int = 0
    calculated: int = 0
    held: int = 0
    created: int = 0
    to_hold: int = 0
    to_calculated: int = 0
    unchanged: int = 0
    recon_stale: int = 0
    skipped: dict = field(default_factory=dict)
    skipped_ids: dict = field(default_factory=dict)

    @property
    def computed(self):
        return self.calculated + self.held

    @property
    def skipped_total(self):
        return sum(self.skipped.values())

    def as_dict(self):
        return {
            'cycle': self.cycle,
            'scope': self.scope,
            'computed': self.computed,
            'calculated': self.calculated,
            'held': self.held,
            'created': self.created,
            'to_hold': self.to_hold,
            'to_calculated': self.to_calculated,
            'unchanged': self.unchanged,
            'recon_stale': self.recon_stale,
            'skipped_total': self.skipped_total,
            'skipped': dict(self.skipped),
            'skipped_ids': {k: list(v) for k, v in self.skipped_ids.items()},
        }


def scope_for_cycle(cycle_month):
    """Every policy the run would consider: the cycle's CONSOLIDATED policies.

    Cycle membership rides policy.ingestion_batch.cycle_month (Policy has no
    cycle field of its own) - the same path the Master Payout sheet scopes on,
    so what the run computes is exactly what that screen shows. A fixture /
    manual policy with no ingestion batch belongs to NO cycle and is out of
    scope by design."""
    return (models.Policy.objects
            .filter(ingestion_batch__cycle_month=cycle_month)
            .select_related('commission_record', 'partner')
            .order_by('policy_no', 'pk'))


def _recon_posture(record):
    """(verified, stale) for an existing record.

    verified: a human-verified reconciliation outcome exists (a MATCHED item,
    or a payout hold someone RELEASED) - never recompute under it.
    stale: unmatched items exist (MISMATCH / NOT_FOUND / PENDING, unreleased) -
    recompute IS allowed, but the items now describe superseded figures, so the
    run says so out loud."""
    if record is None or record.pk is None:
        return False, False
    items = list(record.reconciliations.all())
    if not items:
        return False, False
    verified = any(
        item.match_result == models.MatchResult.MATCHED
        or item.released_at is not None for item in items)
    return verified, not verified


def classify(policy):
    """(skip_reason or None, recon_stale) for ONE policy - PURE record state,
    no engine call. The dry-run preview and the locked write-time re-check
    share this, so what a preview promises is what the run enforces."""
    # s91, FIRST and before the record is even read: a NON-PAYABLE partner's
    # policy is never computed, whatever state its record is in. Order matters
    # twice over - the record-state guards below all return early on
    # `record is None`, and an in-house policy in a fresh cycle has no record,
    # so any later placement would leave the exact case this guards wide open.
    partner = getattr(policy, 'partner', None)
    if partner is not None and not partner.is_payable:
        return SKIP_NON_PAYABLE, False
    record = getattr(policy, 'commission_record', None)
    if record is None:
        return None, False
    if record.status == models.CommissionStatus.APPROVED:
        return SKIP_APPROVED, False
    if record.status == models.CommissionStatus.REJECTED:
        return SKIP_REJECTED, False
    if record.current_step:
        return SKIP_IN_CHAIN, False
    if record.payout_batch_id is not None:
        return SKIP_BATCHED, False
    verified, stale = _recon_posture(record)
    if verified:
        return SKIP_RECON_VERIFIED, False
    return None, stale


def preview(cycle_month):
    """What a run WOULD do, without calling the engine once. Money is never
    computed here - it reports WHICH policies would be recomputed and which
    are protected."""
    models.require_first_of_month(cycle_month, 'cycle_month')
    summary = RunSummary(cycle=cycle_month.strftime('%Y-%m'))
    would_run = []
    for policy in scope_for_cycle(cycle_month):
        summary.scope += 1
        reason, stale = classify(policy)
        if reason:
            summary.skipped[reason] = summary.skipped.get(reason, 0) + 1
            ids = summary.skipped_ids.setdefault(reason, [])
            if len(ids) < ID_SAMPLE_CAP:
                ids.append(policy.pk)
            continue
        if stale:
            summary.recon_stale += 1
        would_run.append(policy)
    return summary, would_run


def _status_counts(cycle_month):
    counts = {}
    for status in (models.CommissionRecord.objects
                   .filter(policy__ingestion_batch__cycle_month=cycle_month)
                   .values_list('status', flat=True)):
        counts[status] = counts.get(status, 0) + 1
    return counts


def _run_one(policy_pk, summary):
    """Compute ONE policy inside its own short transaction, with the record
    row LOCKED and every guard re-checked under that lock. Returns True if the
    engine was called.

    The lock + re-check is what makes the guarantee real: between the scan and
    this moment a human may have submitted, decided, or batched the record, and
    that state must win."""
    with transaction.atomic():
        policy = (models.Policy.objects
                  # 'partner' joined s91: the write-time re-check must read
                  # the payability flag as it is NOW, not as the scan saw it.
                  .select_related('commission_record', 'partner')
                  .get(pk=policy_pk))
        # s91: re-check payability under the lock too, and BEFORE the record
        # branch - the record branch is skipped entirely when no record
        # exists, which is precisely the in-house case.
        if policy.partner_id is not None and not policy.partner.is_payable:
            summary.skipped[SKIP_NON_PAYABLE] = (
                summary.skipped.get(SKIP_NON_PAYABLE, 0) + 1)
            ids = summary.skipped_ids.setdefault(SKIP_NON_PAYABLE, [])
            if len(ids) < ID_SAMPLE_CAP:
                ids.append(policy.pk)
            return False
        record = getattr(policy, 'commission_record', None)
        if record is not None and record.pk is not None:
            # Re-read the record UNDER a row lock, then re-check.
            record = (models.CommissionRecord.objects
                      .select_for_update().get(pk=record.pk))
            policy.commission_record = record
            reason, stale = classify(policy)
            if reason:
                summary.skipped[reason] = summary.skipped.get(reason, 0) + 1
                ids = summary.skipped_ids.setdefault(reason, [])
                if len(ids) < ID_SAMPLE_CAP:
                    ids.append(policy.pk)
                return False
            before_status = record.status
        else:
            stale = False
            before_status = None

        if stale:
            summary.recon_stale += 1
        result = engine.record_commission(policy)

        if before_status is None:
            summary.created += 1
        elif before_status == result.status:
            summary.unchanged += 1
        elif result.status == models.CommissionStatus.HOLD:
            summary.to_hold += 1
        else:
            summary.to_calculated += 1
        if result.status == models.CommissionStatus.HOLD:
            summary.held += 1
        else:
            summary.calculated += 1
        return True


def run_cycle(cycle_month, actor=None, note=''):
    """Compute every eligible policy in the cycle and record ONE audit row.

    Returns a RunSummary. Guarded records are never touched; the engine is the
    only thing that decides a figure. NOT one big transaction: each policy
    commits on its own (see the module docstring) so a concurrent approval is
    never blocked behind the sweep and a mid-run interruption leaves completed
    work committed and the remainder simply un-run (re-running finishes it)."""
    models.require_first_of_month(cycle_month, 'cycle_month')
    before_counts = _status_counts(cycle_month)

    summary = RunSummary(cycle=cycle_month.strftime('%Y-%m'))
    pks = []
    for policy in scope_for_cycle(cycle_month):
        summary.scope += 1
        reason, _stale = classify(policy)
        if reason:
            # Provisional: the locked re-check below is the authority. Only
            # policies that pass the scan are attempted at all.
            summary.skipped[reason] = summary.skipped.get(reason, 0) + 1
            ids = summary.skipped_ids.setdefault(reason, [])
            if len(ids) < ID_SAMPLE_CAP:
                ids.append(policy.pk)
            continue
        pks.append(policy.pk)

    for pk in pks:
        _run_one(pk, summary)

    models.AuditLog.objects.create(
        actor=actor, action=CALC_RUN_AUDIT_ACTION,
        entity_type='CommissionCycle',
        entity_id=cycle_month.strftime('%Y-%m'),
        before_values={'status_counts': before_counts},
        after_values=dict(summary.as_dict(),
                          status_counts=_status_counts(cycle_month),
                          note=note[:200]))
    return summary
