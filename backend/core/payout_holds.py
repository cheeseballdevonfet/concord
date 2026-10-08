"""E7: the 50/50 HEALTH renewal hold - payout-layer derivation + persistence.

THE HOLD IS A PAYOUT-LAYER FACT, NOT AN ENGINE FACT. CommissionRecord money
stays the FULL engine figures; at batch-generate time this module derives,
for a partner whose HEALTH business this cycle is ONLY renewals (the Q1
composition test, grid note 9), the finance-confirmed split (Pooja,
2026-08-05 chat - correspondence/2026-08-05-e7-5050-chat-answers-RECEIVED.md):

    hold HALF OF THE GROSS referral fee BEFORE TDS/GST;
    GST and TDS are then computed ON THE HALF ACTUALLY PAID
    (anything else creates a mismatch during filing).

The percent is CONFIG, NOT CODE: ConfigKey.RENEWAL_HOLD_PCT resolved
ENGINE-FREE here (the recon_config/document_config resolver shape - this
module never imports engine.py, pinned by test). The paid half re-derives
its own GST/TDS with the engine's round-at-END discipline: full-precision
intermediates over paid_gross, each figure quantized HALF_UP to paise
independently. paid_gross itself rounds HALF_UP (partner-favorable on the
odd paisa at 50); held_gross = gross - paid_gross so the gross identity is
exact.

NO SILENT WRONG PAYOUT, three ways:
  * PREDICATE FIRES + NO CONFIGURED PCT -> LOUD ValueError (-> 400). Never
    a silent full pay while the rule is in force; a cycle with no
    candidates is untouched (pre-July cycles unaffected - Q4).
  * CHAIN-CONSISTENCY BELT: before splitting, the FULL chain is re-derived
    from (gross, tds_pct snapshot, resolved GST %, gst_registered); a
    stored figure more than ONE PAISA away means the config moved under
    the record or an audited approvals EDIT override changed the money - a
    mechanical split would silently discard a human decision, so the
    derivation REFUSES naming the record.
  * CONSERVATIVE COMPOSITION: only a canonical FRESH health policy defeats
    the hold. PORTABILITY / CODE_CHANGE / blank / unrecognised do NOT
    (an over-hold is recoverable at release; an over-pay is not;
    portability-counts-as-fresh is exactly Q2(b), open with Rashi).

RELEASE (REL-1, 2026-10-08) is core.hold_release - Finance's act, on the
client's 30% test (D-81 / D-83), paid as one adjustment line. This module
only derives and stores what is HELD; a RELEASED hold on any member record
LOUD-refuses re-generation here (that money has been released).
"""
from collections import OrderedDict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Q

from core import models, normalize

PAISE = Decimal('0.01')
HUNDRED = Decimal(100)
ZERO = Decimal('0')

# The audited action every derived hold writes (append-only AuditLog; the
# release sprint adds payout_hold_released WITH its writer - no false
# surface before then).
AUDIT_ACTION = 'payout_hold_created'

# The rule is HEALTH-segment-scoped (ANSWER-LOG:38 + Q1).
HOLD_PRODUCT = models.ProductLine.HEALTH


def _q(value):
    """Quantize to paise, HALF_UP (the engine's stored-figure discipline)."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


# --- engine-free config resolution (recon_config/document_config shape) ----

def _resolve_calc_value(key, as_of, qualifier=''):
    """The active CalcConfig value for `key`/`qualifier` effective on-or-
    before `as_of`, or None. Latest non-archived effective_month wins
    (engine.resolve_config's rule, re-implemented WITHOUT importing the
    engine - seam (a)).

    QUALIFIER, added s106 for TDS_PCT. Most keys are blank-qualified, but
    TDS_PCT is keyed BY TDS BASIS - engine.resolve_config builds
    {basis: value} from (TDS_PCT, basis) rows. A resolver that hardcoded
    qualifier='' could never see a TDS rate at all, so the default is kept
    blank and the caller names the basis."""
    return (models.CalcConfig.objects
            .filter(key=key, qualifier=qualifier, is_archived=False,
                    effective_month__lte=as_of)
            .order_by('-effective_month', '-id')
            .values_list('value', flat=True)
            .first())


def resolve_hold_pct(as_of):
    """RENEWAL_HOLD_PCT at the CYCLE month (the rule is a payout-cycle
    rule - Q4 'from July'). None = not configured for that cycle."""
    return _resolve_calc_value(models.ConfigKey.RENEWAL_HOLD_PCT, as_of)


def resolve_gst_pct(as_of):
    """GST_PCT at the record's own engine as_of (policy issue date,
    fallback start date - mirrors engine.calculate_for_policy)."""
    return _resolve_calc_value(models.ConfigKey.GST_PCT, as_of)


def resolve_tds_pct(basis, as_of):
    """TDS_PCT for ONE TdsBasis at the record's own engine as_of - the
    same value engine.calculate_for_policy read when it snapshotted
    record.tds_pct, resolved WITHOUT importing the engine (seam (a)).

    Per-record as_of, never the cycle: a versioned TDS change landing
    mid-cycle legitimately gives two records on one document two different
    rates, and each is correct at its OWN date. Comparing either against a
    single cycle-level rate would manufacture a disagreement that is not
    there."""
    return _resolve_calc_value(models.ConfigKey.TDS_PCT, as_of,
                               qualifier=basis)


# --- the split -------------------------------------------------------------

@dataclass(frozen=True)
class HoldSplit:
    """One record's derived withholding: the held GROSS + the paid half's
    own figures (what the batch pays and the documents print)."""
    record_id: int
    policy_no: str
    gross_full: Decimal      # the record's stored (full) gross referral
    held_gross: Decimal      # withheld: hold_pct% of gross, BEFORE TDS/GST
    paid_gross: Decimal      # the taxable value actually advised
    paid_gst: Decimal        # GST on paid_gross (0.00 for non-registered)
    paid_tds: Decimal        # TDS on paid_gross
    paid_net: Decimal        # paid_gross + gst_full - tds_full, quantized
    hold_pct: Decimal


def _tx(policy):
    return normalize.normalize_transaction_type(policy.plan_type)


def _belt(record, gst_pct, gst_registered):
    """The chain-consistency belt: re-derive the FULL engine chain and
    refuse (LOUD) when any stored figure is more than one paisa away -
    D-1 round-at-END legitimately drifts a stored figure by AT MOST a
    paisa against a re-derivation from the 2dp gross; more means the
    config moved under the record or an audited EDIT override changed the
    money. A mechanical split would silently discard that human decision."""
    g = record.gross_referral
    gst_full = (g * gst_pct / HUNDRED) if gst_registered else ZERO
    tds_full = g * record.tds_pct / HUNDRED
    checks = (
        ('GST', _q(gst_full) if gst_registered else Decimal('0.00'),
         record.gst_amount),
        ('TDS', _q(tds_full), record.tds_amount),
        ('net', _q(g + gst_full - tds_full), record.net_payable),
    )
    for label, expected, stored in checks:
        if (stored - expected).copy_abs() > PAISE:
            raise ValueError(
                'Policy %s: stored %s %s is more than a paisa from the '
                're-derived chain (%s) - the config moved under the record '
                'or an audited money override changed it. The 50/50 split '
                'cannot be derived mechanically; resolve the record first '
                '(NO SILENT WRONG PAYOUT).'
                % (record.policy.policy_no, label, stored, expected))


def gst_registration_drift(payable):
    """Every payable record's stored GST, checked against the partner's LIVE
    `gst_registered` flag. Returns a list of messages (possibly empty); it
    never raises, so the caller can compose it with other refusals.

    AUD-B7-004, the GST arm of AUD-B7-002. `Partner.gst_registered` is
    editable in place (AUD-B7-001) while the GST on a record is a SNAPSHOT.
    Measured 2026-08-29 on the real July cycle: flipping the flag on each of
    the 17 GST-registered partners with payable rows, 7 refused and 10
    published an advice reading 'GST not applicable' while its net still
    contained the GST. The 7 that refused did so inside `_belt`, reachable
    only via derive_holds -> _split_record - so whether a partner was
    protected depended on whether they happened to have renewal holds. A
    guard that protects a subset chosen by an unrelated property is a
    coincidence, not a guard.

    WHY THIS IS NARROWER THAN `_belt`, deliberately. The first cut called
    the full chain belt on every payable record. That re-derives GST, TDS
    and net from the stored gross - a much bigger claim than "did the
    registration flag move" - and it took 7 tests RED on synthetic fixtures
    whose amounts were never chain-exact, none of which involved a flag
    edit. Production satisfies the full belt today (62 of 62 payable records
    measured), so the wider check may well be worth making unconditional -
    but as its OWN item, with its own evidence. A check that fires on causes
    it cannot tell apart is the third time this lesson has come up today.

    Both directions are wrong and both are reported: GST charged for a
    partner who is not registered, and no GST charged for one who is. A
    registered partner whose gross is genuinely zero carries no GST and is
    NOT drift - that is the zero-payout case, which has its own block.
    """
    messages = []
    for record in payable:
        partner = record.policy.partner
        gst = record.gst_amount
        gross = record.gross_referral
        if gst is None or gross is None:
            continue
        if not partner.gst_registered and gst > ZERO:
            messages.append(
                'Policy %s: %s carries GST of %s, but the partner master now '
                'says they are NOT GST-registered. The document would print '
                '"no GST is charged" beside a net that contains it.'
                % (record.policy.policy_no, partner.name, gst))
        elif partner.gst_registered and gst <= ZERO and gross > ZERO:
            messages.append(
                'Policy %s: %s is GST-registered on the master, but the '
                'stored money carries no GST on a gross of %s - it was '
                'computed as unregistered.'
                % (record.policy.policy_no, partner.name, gross))
    return messages


def _split_record(record, hold_pct):
    """Derive one record's HoldSplit (pure; raises ValueError on an
    unresolvable GST % or a failed consistency belt). Returns None when
    the held amount rounds below a paisa (sub-paisa holds are unstorable
    and partner-favorable to skip)."""
    policy = record.policy
    partner = policy.partner
    g = record.gross_referral

    as_of = policy.issue_date or policy.start_date
    if as_of is None:
        raise ValueError(
            'Policy %s: no issue/start date - cannot resolve the GST %% '
            'for the paid half (the record should not have computed).'
            % policy.policy_no)

    gst_pct = None
    if partner.gst_registered:
        gst_pct = resolve_gst_pct(as_of)
        if gst_pct is None:
            raise ValueError(
                'Policy %s: no GST %% configured on-or-before %s - the '
                'paid half cannot carry its own GST (Q3). Configure '
                'GST_PCT or resolve the record.' % (policy.policy_no, as_of))

    _belt(record, gst_pct, partner.gst_registered)

    paid_gross = _q(g * (HUNDRED - hold_pct) / HUNDRED)
    held_gross = g - paid_gross
    if held_gross <= ZERO:
        return None

    gst_full = (paid_gross * gst_pct / HUNDRED) \
        if partner.gst_registered else ZERO
    tds_full = paid_gross * record.tds_pct / HUNDRED
    return HoldSplit(
        record_id=record.id,
        policy_no=policy.policy_no,
        gross_full=g,
        held_gross=held_gross,
        paid_gross=paid_gross,
        paid_gst=_q(gst_full) if partner.gst_registered else Decimal('0.00'),
        paid_tds=_q(tds_full),
        paid_net=_q(paid_gross + gst_full - tds_full),
        hold_pct=hold_pct,
    )


def derive_holds(cycle, records, payable):
    """The partner's hold PLAN for `cycle`: OrderedDict record_id ->
    HoldSplit, over ONE partner's scope records (`records` = the full
    Master-Payout list incl. calc-held; `payable` = the payable subset).

    Pure - writes NOTHING (the same derivation backs the live projection,
    the document builders and generate_batch, so the persisted batch and
    the rendered documents cannot disagree). Empty dict when the rule
    selects nothing. Raises ValueError (-> LOUD 400 upstream) when the
    predicate fires but RENEWAL_HOLD_PCT is unconfigured at the cycle
    month, or a candidate fails the consistency belt."""
    candidates = [
        r for r in payable
        if r.policy.product == HOLD_PRODUCT
        and _tx(r.policy) == normalize.TRANSACTION_RENEWAL
        and r.gross_referral is not None and r.gross_referral > ZERO
    ]
    if not candidates:
        return OrderedDict()

    # Q1 composition (health-scoped, conservative): ONLY a canonical FRESH
    # health policy in the partner's cycle scope defeats the hold.
    # REJECTED records are outside the sheet scope by definition.
    # TOPUP-APPLY-1 (s112, D-78): a top-up PRICES as Fresh (the client's
    # written rule) but does not, by itself, defeat the hold - whether a
    # top-up is fresh BUSINESS for the 50% rule is unanswered, and an
    # over-hold is recoverable at release where an over-pay is not.
    for r in records:
        if (r.policy.product == HOLD_PRODUCT
                and _tx(r.policy) == normalize.TRANSACTION_FRESH
                and not normalize.is_top_up(r.policy.plan_type)):
            return OrderedDict()

    pct = resolve_hold_pct(cycle)
    if pct is None:
        raise ValueError(
            'The 50/50 renewal hold selects %d health renewal '
            'polic%s of this renewal-only partner, but RENEWAL_HOLD_PCT '
            'has no configured value on-or-before %s. Set it on the '
            'Calculation Config screen (finance rule, 2026-08-05) - the '
            'payout is never silently paid full while the rule is in '
            'force.' % (len(candidates),
                        'y' if len(candidates) == 1 else 'ies', cycle))
    if pct <= ZERO:
        return OrderedDict()   # an explicit 0 = finance holding nothing
    # Config values are capped at 2dp on entry (GAP-S1e); the storage field
    # carries 4dp scale. Normalize once so every snapshot/label is '50.00'.
    pct = _q(pct)

    plan = OrderedDict()
    for r in candidates:
        split = _split_record(r, pct)
        if split is not None:
            plan[r.id] = split
    return plan


def plans_for_scope(cycle, records, payable):
    """SPRINT_PAYOUT_GUARDS slice 3: derive the hold plan for EVERY partner in
    a whole-cycle scope, in one pass.

    `records` is the cycle's full Master-Payout scope and `payable` its payable
    subset - the CALLER owns that classification (dashboard / reports / invoices
    all apply the same payouts.display_status rule, and this module deliberately
    stays out of the display-status layer). Both are grouped by partner here and
    handed to derive_holds exactly as invoices does per partner, so a read
    surface and a real batch can never derive different splits.

    Returns (plan, blocked):
      plan    - {record_id: HoldSplit} merged across partners (the same shape
                contribution() consumes).
      blocked - {partner_id: reason} for each partner whose derivation REFUSED
                (the rule fires but RENEWAL_HOLD_PCT is unconfigured; a record
                failed the consistency belt; no GST % for the paid half).

    THE REFUSAL IS RETURNED, NOT RAISED, and that is the whole design: an
    aggregate over many partners must not 500 because one partner is
    unparameterized, and it must not fall back to that partner's FULL figure
    either - that overstatement is the defect this slice removes. The caller
    takes the blocked partner's money OUT of its payable totals and reports it
    LOUDLY, so neither an overstated nor a silently-vanished figure is possible
    (NO SILENT WRONG PAYOUT, applied to aggregates)."""
    by_partner_all = OrderedDict()
    for r in records:
        by_partner_all.setdefault(r.policy.partner_id, []).append(r)
    by_partner_payable = {}
    for r in payable:
        by_partner_payable.setdefault(r.policy.partner_id, []).append(r)

    plan = OrderedDict()
    blocked = {}
    for partner_id, recs in by_partner_all.items():
        pay = by_partner_payable.get(partner_id, [])
        if not pay:
            continue                      # nothing payable -> nothing to hold
        try:
            plan.update(derive_holds(cycle, recs, pay))
        except ValueError as exc:
            blocked[partner_id] = str(exc)
    return plan, blocked


def blocked_record_ids(records, blocked):
    """The ids of the records belonging to a partner whose hold plan REFUSED -
    the set every payable aggregate must exclude. Empty when nothing refused
    (the ordinary case), so the common path costs one empty set."""
    if not blocked:
        return frozenset()
    return frozenset(r.id for r in records
                     if r.policy.partner_id in blocked)


def contribution(record, plan):
    """The four figures `record` contributes to the batch totals + the
    documents: the paid-half figures when a split is planned, else the
    stored (full) figures."""
    split = plan.get(record.id) if plan else None
    if split is not None:
        return {'gross': split.paid_gross, 'gst': split.paid_gst,
                'tds': split.paid_tds, 'net': split.paid_net}
    return {'gross': record.gross_referral, 'gst': record.gst_amount,
            'tds': record.tds_amount, 'net': record.net_payable}


def held_total(plan):
    """Sum of the plan's held gross amounts (Python sum, foot-to-paise)."""
    return sum((s.held_gross for s in plan.values()), ZERO)


# --- persistence (inside generate_batch's transaction) ---------------------

def apply_holds(batch, plan, member_ids, actor=None):
    """Persist the plan as CommissionHold rows for `batch`, superseding the
    batch's prior HELD rows (the E2 documents-supersede precedent; the
    append-only AuditLog keeps history - every derivation re-audits).

    REFUSES (LOUD) when any member record carries a RELEASED hold: that
    money has been released (core.hold_release - paid through an adjustment
    line, or by a batch named on the hold), so re-deriving this batch's
    figures under it risks a double pay."""
    released = (models.CommissionHold.objects
                .filter(record_id__in=member_ids,
                        status=models.HoldStatus.RELEASED)
                .select_related('record__policy'))
    first = released.first()
    if first is not None:
        paid_by = ('adjustment line %s' % first.released_adjustment_id
                   if first.released_adjustment_id
                   else 'batch %s' % first.released_batch_id)
        raise ValueError(
            'Policy %s already had its hold RELEASED (%s pays it). '
            'Re-generating this payout under a release risks a double '
            'pay - refusing.' % (first.record.policy.policy_no, paid_by))

    (models.CommissionHold.objects
     .filter(status=models.HoldStatus.HELD)
     .filter(Q(batch=batch) | Q(record_id__in=list(plan)))
     .delete())

    holds = []
    for split in plan.values():
        hold = models.CommissionHold.objects.create(
            record_id=split.record_id,
            kind=models.HoldKind.RENEWAL_5050,
            status=models.HoldStatus.HELD,
            held_amount=split.held_gross,
            hold_pct=split.hold_pct,
            batch=batch,
            notes='%s%% of gross held - renewal-only health business '
                  '(Q1/Q3, Pooja 2026-08-05).' % split.hold_pct)
        holds.append(hold)
        models.AuditLog.objects.create(
            actor=actor if getattr(actor, 'pk', None) else None,
            action=AUDIT_ACTION,
            entity_type='CommissionHold', entity_id=str(hold.pk),
            before_values=None,
            after_values={
                'record_id': split.record_id,
                'policy_no': split.policy_no,
                'batch_id': batch.pk,
                'kind': str(models.HoldKind.RENEWAL_5050),
                'status': str(models.HoldStatus.HELD),
                'hold_pct': str(split.hold_pct),
                'gross_referral': str(split.gross_full),
                'held_amount': str(split.held_gross),
                'paid_gross': str(split.paid_gross),
                'paid_gst': str(split.paid_gst),
                'paid_tds': str(split.paid_tds),
                'paid_net': str(split.paid_net),
                'basis': 'HALF OF GROSS BEFORE TDS/GST; GST+TDS on the '
                         'paid half (Q3, Pooja 2026-08-05)',
            })
    return holds


def stored_holds(batch):
    """The batch's persisted HELD rows (the withheld fact a generated
    batch shows; the live plan backs an ungenerated projection)."""
    return list(models.CommissionHold.objects
                .filter(batch=batch, status=models.HoldStatus.HELD)
                .select_related('record__policy')
                .order_by('record__policy__policy_no'))


def paid_split_for(record):
    """GAP-S5a R2: what a batch ACTUALLY PAID on `record`, when that batch
    withheld half of it - the HoldSplit re-derived from the record under the
    hold's own snapshotted percentage, or None when the record's own payout
    batch holds nothing on it (the stored figures were paid in full).

    A cancelled policy's recovery is "the figures paid" (D-61). R1 copied the
    record's stored figures, which are the FULL engine figures by design
    (the CommissionHold docstring: provenance stays whole; the paid half is
    printed on the documents). For a renewal-only partner that overstated
    the claim by the held half - money the partner never received. This is
    the one place the paid half is reconstructed, by the same arithmetic
    (_split_record) the generation used, and it REFUSES (ValueError) when
    the re-derived held gross does not equal the stored held_amount: the
    record or the config moved under the hold, and a recovery must never
    guess at what was paid.

    A RELEASED hold means the run-2 batch paid the held half too, so the
    full figures are what was paid - None here, deliberately."""
    if record is None or record.payout_batch_id is None:
        return None
    hold = (models.CommissionHold.objects
            .filter(record=record, batch_id=record.payout_batch_id,
                    status=models.HoldStatus.HELD)
            .order_by('-id').first())
    if hold is None:
        return None
    split = _split_record(record, _q(hold.hold_pct))
    if split is None or split.held_gross != hold.held_amount:
        raise ValueError(
            'Policy %s: the paid half cannot be restated - the stored hold '
            'withheld %s but re-deriving the %s%% split from the record '
            'today gives %s. The record or the GST config moved under the '
            'hold; state what was paid from the frozen batch documents and '
            'record the cancellation once that is resolved.'
            % (record.policy.policy_no, hold.held_amount, hold.hold_pct,
               split.held_gross if split is not None else 'nothing'))
    return split
