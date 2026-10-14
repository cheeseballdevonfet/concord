"""s64 RUN-SITE S-4: the PRODUCTION calculation run (the DR-2 calc-run site).

Until this module, nothing in production ever persisted a CommissionRecord:
engine.record_commission had exactly one non-test caller (the dev seed), so
"Referral Calculation Execution" was an audited event with no site. This is
that site - a cycle-scoped sweep that calls the BLESSED engine per policy and
records ONE audit row describing what the run did.

SEAM (a) - UNTOUCHED. This module calls engine.record_commission for the
cycle run and - since ADJ-1 (s109 follow-on 4) - engine.resolve_config +
engine.compute_from_gross for an ADJUSTMENT's figures (adjustment_figures
below); it imports nothing else from engine, never re-implements a formula,
never rounds, never reads a rate. The engine's compute region stays
md5-frozen and byte-identical (an import-surface test pins the exact
three-name surface).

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
from decimal import Decimal

from django.db import transaction

from core import (cancellation_guard, engine, models, multi_year_base,
                  multi_year_guard,
                  pa_guard, policy_facts, remark_guard, twin_premium_guard,
                  zero_premium_guard, zero_sweep)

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
    # PAY-3: how many CALCULATED zeros this run routed to HOLD, and which.
    zero_held: int = 0
    zero_held_ids: list = field(default_factory=list)
    # AUD-E1-002 (s107 follow-on 45): a ZERO net premium held for review -
    # the other finished-looking nil, on a zero BASE instead of a zero rate.
    zero_premium_held: int = 0
    zero_premium_held_ids: list = field(default_factory=list)
    # AUD-H2-002 (s107 follow-on 45): a cycle twin under another partner
    # carries a DIFFERENT premium - which copy is the base is undecided.
    twin_premium_held: int = 0
    twin_premium_held_ids: list = field(default_factory=list)
    # F-4: how many Fire records this run held because a Remark it cannot read
    # decides the very rate it was about to pay on.
    remark_held: int = 0
    remark_held_ids: list = field(default_factory=list)
    multi_year_held: int = 0
    multi_year_held_ids: list = field(default_factory=list)
    # s102 / D-23: personal accident business priced off the health PA row.
    pa_row_held: int = 0
    pa_row_held_ids: list = field(default_factory=list)
    # GAP-S5a R1 / D-61: records of CANCELLED policies held out of payout.
    cancelled_held: int = 0
    cancelled_held_ids: list = field(default_factory=list)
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
            'zero_held': self.zero_held,
            'zero_held_ids': list(self.zero_held_ids),
            'zero_premium_held': self.zero_premium_held,
            'zero_premium_held_ids': list(self.zero_premium_held_ids),
            'twin_premium_held': self.twin_premium_held,
            'twin_premium_held_ids': list(self.twin_premium_held_ids),
            'remark_held': self.remark_held,
            'remark_held_ids': list(self.remark_held_ids),
            'multi_year_held': self.multi_year_held,
            'multi_year_held_ids': list(self.multi_year_held_ids),
            'pa_row_held': self.pa_row_held,
            'pa_row_held_ids': list(self.pa_row_held_ids),
            'cancelled_held': self.cancelled_held,
            'cancelled_held_ids': list(self.cancelled_held_ids),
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


# ---------------------------------------------------------------------------
# PAY-3 / AUD-P1-003 - the UNEXPLAINED ZERO routes to HOLD
# ---------------------------------------------------------------------------
# Pooja, 2026-08-12, answering our own question about the zero-rate portability
# rows: "Hold policy for review for now, in future, we can make it zero if
# management confirms". Until s97 the platform only WARNED: a zero-rate record
# stayed CALCULATED, walked all four approval steps to APPROVED with four
# distinct actors (AUD-P1-003 observed exactly that on a real record), and once
# APPROVED the run SKIPS it - so the answer she had already given could no
# longer reach the record it was about.
#
# APPLIED HERE, NOT IN engine.py. The engine's arithmetic is right and it is
# blessed + md5-frozen (D-05); what changes is what the PLATFORM does with a
# zero it cannot explain, which is a routing decision and belongs at the only
# production run site. No formula, rate, GST/TDS % or basis rule is touched -
# seam (a) is not crossed. The zero verdict itself is not re-derived either:
# zero_sweep.flag_for is the ONE predicate (a second copy of the rule would be
# the real defect).
ZERO_HOLD_PREFIX = 'ZERO PAYOUT HELD FOR REVIEW (finance, 2026-08-12). '


def _hold_unexplained_zero(record):
    """Route a CALCULATED record that pays nothing for NO recorded reason to
    HOLD, carrying the sweep's own sentence as the hold reason. Returns True
    when it moved the record.

    An EXPLAINED zero (the engine's FORCE_NIL code-change NIL) is left alone -
    the engine recorded WHY, which is the whole distinction the sweep draws.
    The money is nulled to the engine's own HOLD shape (NULL money + reason);
    `applied_rules` is KEPT, so the grid cell that produced the zero is still
    named on the record someone has to triage."""
    if record.status != models.CommissionStatus.CALCULATED:
        return False
    flag = zero_sweep.flag_for(record)
    if flag is None or flag['explained']:
        return False
    # ZERO-DISPOSE-1 (s112): finance's confirmation RECORDED ON THE POLICY
    # (policy_facts.ZERO_CONFIRMED - one audited writer) is the disposition
    # the client named for this hold: "in future, we can make it zero if
    # management confirms". The stage gate and the zero-premium guard
    # already read it; the run did not, so a confirmed zero was re-held on
    # every recompute. The sweep's own verdict is untouched - the row still
    # reads as a zero no RULE explains, and the approval belt still asks
    # for its token.
    if policy_facts.zero_confirmed(record.policy):
        return False
    record.status = models.CommissionStatus.HOLD
    record.hold_reason = (ZERO_HOLD_PREFIX + flag['note'])[:500]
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
    return True


# ---------------------------------------------------------------------------
# AUD-E1-002 / AUD-H2-002 (s107 follow-on 45) - the two PREMIUM guards
# ---------------------------------------------------------------------------
# SAME SHAPE AND SAME REASONING AS PAY-3 ABOVE: applied HERE, at the only
# production run site, after the engine and before the counters read the
# status; no formula, rate or basis is touched (seam (a) untouched); each is
# ONE predicate module whose flag_for the approval belt re-checks.
#
# A ZERO NET PREMIUM computes an all-zero CALCULATED record (the engine gate
# holds NULL and negative, not 0.00) - the other finished-looking nil, on a
# zero BASE. D-24 shows such a zero can be a nil BY RULE (a multi-year renewal
# already paid), so it HOLDs for review rather than refusing: finance records
# the rule (then it is EXPLAINED and passes) or corrects the source.
#
# A TWIN PREMIUM: the same insurer + policy number in the same cycle under
# another partner with a DIFFERENT premium (the June addendum block, 4 of 7
# pairs). D-04 settled the partner; nobody settled which copy's premium is
# the base, so the payable copy HOLDs until finance does.
ZERO_PREMIUM_HOLD_PREFIX = (
    'ZERO PREMIUM HELD FOR REVIEW (AUD-E1-002, 2026-09-07). ')
TWIN_PREMIUM_HOLD_PREFIX = (
    'TWIN PREMIUM HELD FOR REVIEW (AUD-H2-002, 2026-09-07). ')


def _hold_with(record, guard, prefix):
    """Route a CALCULATED record the guard flags to HOLD with the guard's
    own sentence behind `prefix`. Returns True when it moved the record.
    Money is nulled to the engine's own HOLD shape; `applied_rules` is KEPT
    so the cell that produced the figure is still named for whoever
    triages."""
    if record.status != models.CommissionStatus.CALCULATED:
        return False
    flag = guard.flag_for(record)
    if flag is None:
        return False
    record.status = models.CommissionStatus.HOLD
    record.hold_reason = (prefix + flag['note'])[:500]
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
    return True


def _hold_zero_premium(record):
    """AUD-E1-002: a payable figure computed on a ZERO net premium, with no
    recorded reason for paying nothing, HOLDs for review."""
    return _hold_with(record, zero_premium_guard, ZERO_PREMIUM_HOLD_PREFIX)


def _hold_twin_premium(record):
    """AUD-H2-002: a payable figure whose cycle twin under another partner
    carries a different premium HOLDs until the base is decided."""
    return _hold_with(record, twin_premium_guard, TWIN_PREMIUM_HOLD_PREFIX)


# F-4: the Fire Remark the rate path cannot read (see core/remark_guard.py).
# SAME SHAPE AND SAME REASONING AS PAY-3 ABOVE: applied HERE, at the only
# production run site, NOT in engine.py - the engine's arithmetic is blessed
# and md5-frozen (D-05), and what changes is only what the PLATFORM does with
# a rate it cannot stand behind. No formula, rate, GST/TDS % or basis rule is
# touched; seam (a) is not crossed. The verdict is not re-derived either -
# remark_guard.flag_for is the ONE predicate.
REMARK_HOLD_PREFIX = 'FIRE LINE UNCONFIRMED (finance, 2026-08-14). '


def _hold_unreadable_fire_remark(record):
    """Route a record priced on the ASSUMED Fire row, but carrying a Remark
    nothing in the rate path can read, to HOLD. Returns True when it moved the
    record.

    Money is nulled to the engine's own HOLD shape; `applied_rules` is KEPT so
    the cell that produced the assumed rate is still named for whoever
    triages. A blank remark is the blessed Preferred case (D-15/D-22) and is
    never touched - which is why this fires on nothing in the July book."""
    if record.status != models.CommissionStatus.CALCULATED:
        return False
    flag = remark_guard.flag_for(record)
    if flag is None:
        return False
    record.status = models.CommissionStatus.HOLD
    record.hold_reason = (REMARK_HOLD_PREFIX + flag['note'])[:500]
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
    return True


# s101 / C-04: the multi-year premium BASE nobody has confirmed for THIS
# policy (see core/multi_year_guard.py). SAME SHAPE AND SAME REASONING AS THE
# TWO GUARDS ABOVE: applied HERE, at the only production run site, NOT in
# engine.py - the engine prices a FRESH policy on its full net premium and
# that arithmetic is blessed and md5-frozen; what changes is only what the
# PLATFORM does with a figure whose base is contested. The verdict is not
# re-derived either - multi_year_guard.flag_for is the ONE predicate.
# 2026-10-12 (MY-FULL-1): the label dropped its '(C-04, 2026-08-25)' - C-04
# is settled (D-40) and the way out is on the record (core.hold_confirm).
MULTI_YEAR_HOLD_PREFIX = 'MULTI-YEAR BASE UNCONFIRMED. '


def _apply_multi_year_term(record):
    """MY-1 (2026-10-14): a CALCULATED record whose multi-year policy Finance
    confirmed to pay on its premium divided by its term gets its five
    figures from that base - by approvals.formula_set, the derivation the
    approve-time belt checks (the frozen engine priced the full base; its
    rate and TDS stand). The divided base is stamped in applied_rules so the
    drawer's chain starts from it. Returns True when it re-derived."""
    if record.status != models.CommissionStatus.CALCULATED:
        return False
    policy = record.policy
    term = multi_year_base.confirmed_term(policy)
    if term is None:
        return False
    from core import approvals          # approvals reads guards that read us
    rules = dict(record.applied_rules or {})
    rules.pop('multi_year_term', None)
    record.applied_rules = rules
    expected, problem = approvals.formula_set(record)
    if expected is None:
        record.status = models.CommissionStatus.HOLD
        record.hold_reason = ('MULTI-YEAR TERM: the divided figures cannot '
                              'be derived - %s.' % problem)[:500]
        for field in approvals.FORMULA_FIELDS + ('rate_used', 'tds_pct'):
            setattr(record, field, None)
        record.save()
        return True
    mb = rules.get('motor_basis') or {}
    full = (policy.od_amount if mb.get('base_field') == 'od_amount'
            else policy.net_premium)
    rules['multi_year_term'] = {
        'term_years': term,
        'base_field': ('od_amount' if mb.get('base_field') == 'od_amount'
                       else 'net_premium'),
        'full_base': str(full),
        'divided_base': str(multi_year_base.divided(full, term)),
    }
    record.applied_rules = rules
    for field in approvals.FORMULA_FIELDS:
        setattr(record, field, expected[field])
    record.save(update_fields=list(approvals.FORMULA_FIELDS)
                + ['applied_rules', 'updated_at'])
    return True


def _hold_unconfirmed_multi_year(record):
    """Route a CALCULATED multi-year record whose premium base the client has
    not confirmed for that policy to HOLD. Returns True when it moved the
    record. Money is nulled to the engine's own HOLD shape; `applied_rules`
    is KEPT so the cell that produced the figure is still named for whoever
    triages. A policy carrying the audited per-policy confirmation
    (multi_year_guard.CONFIRMED_BASE_ATTR) is never touched."""
    if record.status != models.CommissionStatus.CALCULATED:
        return False
    flag = multi_year_guard.flag_for(record)
    if flag is None:
        return False
    record.status = models.CommissionStatus.HOLD
    record.hold_reason = (MULTI_YEAR_HOLD_PREFIX + flag['note'])[:500]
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
    return True


# s102 / D-23: personal accident business priced on something other than
# the health grid's own PA row (see core/pa_guard.py). SAME SHAPE AND SAME
# REASONING AS THE THREE GUARDS ABOVE: applied HERE, at the only production
# run site, NOT in engine.py; the verdict is pa_guard.flag_for, the ONE
# predicate. `health_rate_row` puts every insurer on its ordinary row, so
# without this a PA policy on HEALTH is a plausible number with nothing to
# look at.
PA_ROW_HOLD_PREFIX = 'PERSONAL ACCIDENT ROW UNCONFIRMED (D-23, 2026-08-26). '


# GAP-S5a R1 / D-61: a CANCELLED policy is never paid. SAME SHAPE AS THE TWO
# GUARDS ABOVE - a read-only predicate at the run site, the verdict and the
# hold both authored in core/cancellation_guard.py (the ONE implementation;
# recoveries.record_cancellation applies the same hold the moment the fact
# is recorded, and this re-asserts it on every run so a recompute can never
# quietly price a cancelled policy back in). Checked BEFORE the row guards:
# a cancelled policy's row is not a question anyone needs answered.
CANCELLED_HOLD_PREFIX = cancellation_guard.HOLD_PREFIX


def _hold_cancelled(record):
    """Route a computed record of a CANCELLED policy to HOLD. Returns True
    when it moved (or re-worded) the record. A record already in a payout
    batch is never touched - the Recovery answers for money that left."""
    flag = cancellation_guard.flag_for(record)
    if flag is None:
        return False
    cancellation_guard.apply_hold(record, flag['note'])
    return True


def _hold_pa_off_row(record):
    """Route a CALCULATED personal-accident HEALTH record that did not price
    on ROW_PA to HOLD. Returns True when it moved the record. Money is nulled
    to the engine's own HOLD shape; `applied_rules` is KEPT so the cell that
    produced the figure is still named for whoever triages."""
    if record.status != models.CommissionStatus.CALCULATED:
        return False
    flag = pa_guard.flag_for(record)
    if flag is None:
        return False
    record.status = models.CommissionStatus.HOLD
    record.hold_reason = (PA_ROW_HOLD_PREFIX + flag['note'])[:500]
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
    return True


# AUD-E2-003 (s107 follow-on 48): the per-record money trail.
# The run's own audit row says how many records moved between statuses; it
# has never said WHICH record's figures changed, or from what. A recompute
# that moves a rate leaves the status alone and was therefore invisible.
MONEY_AUDIT_ACTION = 'commission_recomputed'

# What a reader needs to answer "why is this figure what it is": the whole
# stored money set, plus the two fields that say whether it pays at all.
MONEY_AUDIT_FIELDS = (
    'status', 'hold_reason', 'rate_used', 'gross_referral', 'gst_amount',
    'final_referral', 'tds_pct', 'tds_amount', 'net_payable')


def money_snapshot(record):
    """The record's stored money set as exact-decimal STRINGS (never floats,
    never re-formatted), or None when no record exists yet."""
    if record is None or record.pk is None:
        return None
    out = {}
    for field in MONEY_AUDIT_FIELDS:
        value = getattr(record, field, None)
        out[field] = None if value is None else str(value)
    return out


def _audit_money_change(record, before, after, actor):
    """ONE AuditLog row per record whose figures MOVED. Returns whether a
    row was written.

    Silent when nothing changed: a cycle that recomputes 200 records to the
    same numbers must not write 200 rows, or the trail this exists to
    create is the thing that buries it.
    """
    if before == after:
        return False
    models.AuditLog.objects.create(
        actor=actor, action=MONEY_AUDIT_ACTION,
        entity_type='CommissionRecord', entity_id=str(record.pk),
        before_values=before if before is not None else {'existed': False},
        after_values=dict(after, policy_id=record.policy_id))
    return True


def _run_one(policy_pk, summary, actor=None):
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
        # AUD-E2-003: snapshot BEFORE the engine writes, inside the same
        # row lock, so the before/after pair cannot be raced.
        money_before = money_snapshot(record)
        result = engine.record_commission(policy)
        # MY-1: a multi-year policy confirmed on a divided base takes its
        # figures from that base before any guard reads them.
        _apply_multi_year_term(result)
        # PAY-3: the engine's figure stands; what the platform DOES with an
        # unexplainable zero is decided here, before the counters read the
        # status - so `held` / `to_hold` count it as the hold it now is.
        if _hold_unexplained_zero(result):
            summary.zero_held += 1
            if len(summary.zero_held_ids) < ID_SAMPLE_CAP:
                summary.zero_held_ids.append(result.pk)
        # s107 follow-on 45, after the zero sweep for the same reason: a
        # zero BASE is the next most fundamental finding, then a base that
        # is DISPUTED between two copies.
        elif _hold_zero_premium(result):
            summary.zero_premium_held += 1
            if len(summary.zero_premium_held_ids) < ID_SAMPLE_CAP:
                summary.zero_premium_held_ids.append(result.pk)
        elif _hold_twin_premium(result):
            summary.twin_premium_held += 1
            if len(summary.twin_premium_held_ids) < ID_SAMPLE_CAP:
                summary.twin_premium_held_ids.append(result.pk)
        # F-4, after the zero sweep on purpose: a record the zero sweep has
        # already held is no longer CALCULATED, so it cannot be double-held,
        # and the zero is the more fundamental finding of the two.
        elif _hold_unreadable_fire_remark(result):
            summary.remark_held += 1
            if len(summary.remark_held_ids) < ID_SAMPLE_CAP:
                summary.remark_held_ids.append(result.pk)
        # s101, after the two above for the same reason: a record already
        # held is no longer CALCULATED and cannot be double-held.
        elif _hold_unconfirmed_multi_year(result):
            summary.multi_year_held += 1
            if len(summary.multi_year_held_ids) < ID_SAMPLE_CAP:
                summary.multi_year_held_ids.append(result.pk)
        # s102, fourth for the same reason.
        elif _hold_cancelled(result):
            summary.cancelled_held += 1
            if len(summary.cancelled_held_ids) < ID_SAMPLE_CAP:
                summary.cancelled_held_ids.append(result.pk)
        elif _hold_pa_off_row(result):
            summary.pa_row_held += 1
            if len(summary.pa_row_held_ids) < ID_SAMPLE_CAP:
                summary.pa_row_held_ids.append(result.pk)

        # AUD-E2-003, AFTER every hold guard above has had its say: a
        # guard that turns a computed figure into a HOLD is part of what
        # this record's money became, and auditing before them would record
        # a state that never reached the database.
        result.refresh_from_db()
        _audit_money_change(result, money_before, money_snapshot(result),
                            actor)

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
        _run_one(pk, summary, actor=actor)

    models.AuditLog.objects.create(
        actor=actor, action=CALC_RUN_AUDIT_ACTION,
        entity_type='CommissionCycle',
        entity_id=cycle_month.strftime('%Y-%m'),
        before_values={'status_counts': before_counts},
        after_values=dict(summary.as_dict(),
                          status_counts=_status_counts(cycle_month),
                          note=note[:200]))
    return summary


# ---------------------------------------------------------------------------
# ADJ-1 (D-39, s109 follow-on 4): an ADJUSTMENT's figures - the ONE place
# they are derived. An adjustment is an ex-GST gross referral finance enters
# for a partner with no policy row behind it; its GST, final referral, TDS
# and net must be what a policy's would be on the same gross. So this calls
# the blessed engine's pure back-half on that gross with the config effective
# for the cycle - the same round-at-end arithmetic (D-06), the same GST /
# TDS rules - and nothing is re-derived anywhere. This is the production run
# site, the only sanctioned importer of engine.py (seam (a)); the import
# surface pinned by tests_calc_runs is exactly record_commission,
# resolve_config and compute_from_gross.
# ---------------------------------------------------------------------------

def adjustment_figures(gross_amount, gst_registered, tds_basis, as_of):
    """GST / final / TDS / net for an ex-GST gross, with the percentages the
    figures were derived from. LOUD ValueError when the cycle has no GST %
    (for a GST-registered partner) or no TDS % for the basis - the engine's
    own precondition, never a default (NO SILENT WRONG PAYOUT)."""
    gross = Decimal(str(gross_amount))
    if gross <= 0:
        raise ValueError('adjustment gross must be greater than zero, got %s'
                         % gross)
    if tds_basis not in models.TdsBasis.values:
        raise ValueError('unknown TDS basis %r' % (tds_basis,))
    cfg = engine.resolve_config(as_of)
    tds_pct = cfg.tds_pct.get(tds_basis)
    if tds_pct is None:
        raise ValueError('no TDS %% is configured for basis %s effective on or '
                         'before %s - add the config row first, never a default'
                         % (tds_basis, as_of))
    if gst_registered and cfg.gst_pct is None:
        raise ValueError('no GST %% is configured effective on or before %s and '
                         'the partner is GST-registered - add the config row '
                         'first, never a default' % as_of)
    back = engine.compute_from_gross(gross, tds_pct, cfg.gst_pct,
                                     bool(gst_registered))
    return {
        'gross_amount': gross,
        'gst_registered': bool(gst_registered),
        'tds_basis': tds_basis,
        'gst_pct': (Decimal(cfg.gst_pct) if gst_registered else Decimal('0.00')),
        'tds_pct': Decimal(tds_pct),
        'gst_amount': back['gst_amount'],
        'final_referral': back['final_referral'],
        'tds_amount': back['tds_amount'],
        'net_payable': back['net_payable'],
    }
