"""Concord commission calculation engine (M3, Sprint 1, sign-off seam (a)).

BLESSED CALCULATION LOGIC - this module moves real money. It is pure,
deterministic, and CONFIG-DRIVEN: it reads versioned CalcConfig + RateGrid
DATA and hardcodes NO rate / GST / TDS / tier constant. Every unresolved or
ambiguous input routes to HOLD with a reason and leaves money fields NULL -
NEVER a fabricated number (NO SILENT WRONG PAYOUT).

Per-policy chain (finance sign-off 2026-07-06 + grid reply 2026-07-08):

    gross_referral = net_premium x referral_rate% / (1 + gst%)   (see below)
    gst_amount     = gross_referral x gst%     (only if partner GST-registered)
    final_referral = gross_referral + gst_amount
    tds_amount     = gross_referral x tds%     (TDS BASE = the ex-GST GROSS
                                                referral, not the GST-inclusive
                                                payable - confirmed against the
                                                real May-2026 Master Payout pivot)
    net_payable    = final_referral - tds_amount

Formula corrections proven RED->GREEN session 20 (design-first re-bless):
  G1 - the grid referral rate is INCLUSIVE of GST on the net premium, so the
       ex-GST base divides it back out: base = net x rate / (1 + gst%). The
       divisor is CONFIG-DERIVED from the resolved GST% (never a 1.18 literal)
       and applies to EVERY partner - a non-GST-registered partner receives the
       base with NO GST re-added (about gst% below the headline grid rate).
       gst% is therefore REQUIRED for all partners; a missing GST% is a HOLD.
  G2 - the partner tier (85% / 70% slab) is BAKED INTO the per-slab grid:
       each partner's slab reads its own grid and the grid cell IS the
       final referral rate. There is NO separate x tier factor (it would
       double-count). The vestigial TIER_PCT engine path is retired.

RATE SOURCE (BLESS sprint, 2026-08-03, seam (a) under session sign-off):
`calculate_for_policy` resolves rates via the D2 dimensional grid ONLY -
`rate_resolver.resolve_rate` over ACTIVE RateGridVersions (slab via
partner_slabs.slab_for; provenance = rate_cell + applied_rules). The legacy
flat models.RateGrid table is OUT of the money path (it remains only behind
the M2 grids.py upload/preview screen, pending that screen's own D2
migration). Every resolver HOLD maps into the CommissionRecord HOLD shape
as '[CATEGORY] reason' with the resolver's applied_rules persisted.

TRANSACTION-TYPE GATE (GAP-S1h, wired this sprint - finance C6 + s24-2.9,
approved 2026-07-13): plan_type is canonicalised via
normalize.normalize_transaction_type. 'code change' (the FIRST year of a
renewal) pays NIL for ANY product - an explicit all-zero CALCULATED record
with FORCE_NIL provenance, never a silent skip; RENEWAL drives is_renewal;
FRESH / PORTABILITY compute normally; None/unrecognised (incl. 'Top Up'
and blank) HOLDs - never guessed into a member.

Rounding policy (finance D-1, 2026-07-24 - option (a) round-at-END; source:
correspondence/2026-07-24-rounding-decision-RECEIVED.md, "Concord Logic
Validation and Spec - Domain Review" Section 15(B)): ALL intermediate values
carry FULL precision; each stored/displayed money component is quantized
HALF_UP to paise (2 dp) INDEPENDENTLY from its OWN full-precision value
(GST and TDS are taken on the UNROUNDED gross; final and net are the
quantized full-precision sums - gross_full + gst_full / final_full - tds_full
- NOT sums of the already-rounded parts). This TRADES the exact re-sum
property (stored gross+GST may differ from stored final by up to one paise)
for per-figure accuracy against the source sheet's subtotal-over-unrounded
basis. It SUPERSEDES the earlier option (b) round-each-figure (Pooja
2026-07-13), per Pooja+Deepak's 2026-07-24 concurrence. The source
spreadsheet carries full float precision; engine figures agree with it to
within a paise (see GAP-S1d).

SCOPE: Health / Life / SME / Travel since Sprint 1; MOTOR RELEASED s107
(2026-08-31, recorded go) - the OD/TP basis gates against the versioned
MotorBasisRule matrix in step 8, an OD row prices on od_amount, and every
underivable link HOLDs naming its gap. The renewal-only 50/50 release
split has no data home yet (GAP-S1b); a renewal for a renewal-hold
partner routes to HOLD.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from core import (models, motor_basis, motor_vehicle_rows, normalize,
                  policy_facts)

PAISE = Decimal('0.01')
HUNDRED = Decimal(100)


# ---------------------------------------------------------------------------
# Resolved config (a pure snapshot of the active versioned CalcConfig)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ResolvedConfig:
    """The engine's view of config effective on-or-before a cycle month.
    A value that has no active row is None here, which the engine turns into
    a HOLD at compute time (never a default)."""
    gst_pct: Optional[Decimal]
    tds_pct: dict           # TdsBasis value -> Decimal (percent)
    renewal_hold_pct: Optional[Decimal]
    # NOTE (candidate re-bless, session 20): the partner tier is now baked into
    # the per-partner-type grid rate (G2), so the engine no longer resolves a
    # separate TIER_PCT. The ConfigKey.TIER_PCT vocabulary member is retained
    # but UNREAD; its formal removal is deferred to the bless sprint.


def resolve_config(as_of) -> ResolvedConfig:
    """Pick the latest active value per (key, qualifier) effective on-or-
    before `as_of`. Archived rows are ignored; a superseded value survives
    only as history."""
    rows = (models.CalcConfig.objects
            .filter(is_archived=False, effective_month__lte=as_of)
            .order_by('key', 'qualifier', '-effective_month'))
    picked = {}
    for r in rows:
        k = (r.key, r.qualifier)
        if k not in picked:            # first seen == latest effective_month
            picked[k] = r.value
    return ResolvedConfig(
        gst_pct=picked.get((models.ConfigKey.GST_PCT, '')),
        tds_pct={b: picked.get((models.ConfigKey.TDS_PCT, b))
                 for b in models.TdsBasis.values},
        renewal_hold_pct=picked.get((models.ConfigKey.RENEWAL_HOLD_PCT, '')),
    )


# ---------------------------------------------------------------------------
# Result of a calculation - mirrors the CommissionRecord money/snapshot fields
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CalcResult:
    status: str
    hold_reason: str = ''
    # AUD-2ND-004: carried BESIDE the reason, never flattened into it.
    hold_category: str = ''
    rate_grid: object = None      # legacy flat-grid FK: ALWAYS None on new
    #                               calcs (kept so recompute clears stale
    #                               provenance on historical records)
    rate_cell: object = None      # D2 provenance: the RateGridCell used
    applied_rules: Optional[dict] = None   # resolver/gate provenance snapshot
    rate_used: Optional[Decimal] = None
    gross_referral: Optional[Decimal] = None
    gst_amount: Optional[Decimal] = None
    final_referral: Optional[Decimal] = None
    tds_pct: Optional[Decimal] = None
    tds_amount: Optional[Decimal] = None
    net_payable: Optional[Decimal] = None

    @property
    def is_hold(self):
        return self.status == models.CommissionStatus.HOLD


def _hold(reason, applied_rules=None, category='') -> CalcResult:
    """A HOLD. `category` is a ResolveHoldCategory when the hold came from
    the resolver, and blank when it came from a gate upstream of it - which
    is a real distinction, not a missing value, and is why blank is never
    filled in with a guess."""
    return CalcResult(status=models.CommissionStatus.HOLD,
                      hold_reason=reason, applied_rules=applied_rules,
                      hold_category=category)


def _q(value: Decimal) -> Decimal:
    """Quantize to paise, HALF_UP."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def is_renewal(policy) -> bool:
    """Renewal signal = the CANONICAL transaction type (GAP-S1h: single
    source normalize.TRANSACTION_TYPES, derived from the source 'Plan
    Type' column)."""
    return (normalize.normalize_transaction_type(policy.plan_type)
            == normalize.TRANSACTION_RENEWAL)


# ---------------------------------------------------------------------------
# The pure arithmetic core - inputs already validated, all Decimals present
# ---------------------------------------------------------------------------

def compute_from_gross(gross_referral: Decimal, tds_pct: Decimal,
                       gst_pct: Optional[Decimal],
                       gst_registered: bool) -> dict:
    """Pure back-half: GST, final referral, TDS, net payable from a given
    FULL-PRECISION gross referral. Round-at-END (finance D-1, 2026-07-24,
    option (a)): intermediates carry full precision, and every STORED figure
    is quantized to paise HALF_UP INDEPENDENTLY from its own full-precision
    value - GST and TDS are taken on the UNROUNDED gross, and final / net are
    the quantized full-precision sums (gross_full + gst_full / final_full -
    tds_full), NOT sums of the already-rounded parts. Consequence: a stored
    gross+GST (or final-TDS) may differ from the stored final (or net) by up
    to one paise (round-at-end trades exact re-sum for per-figure accuracy -
    Section 15(B)). TDS base is the gross referral (not the GST-inclusive
    payable). gst_pct is used only when gst_registered (else GST is an
    explicit 0.00, not NULL). `gross_referral` is taken as authoritative AT
    FULL PRECISION - the caller supplies the UNROUNDED base (engine path) or
    the real figure (golden back-half anchor)."""
    if gst_registered and gst_pct is None:
        # Precondition: calculate_for_policy HOLDs before reaching here when a
        # GST-registered partner has no GST % configured. Fail LOUD if a
        # future caller violates it, rather than a bare TypeError.
        raise ValueError('compute_from_gross: gst_registered=True requires a '
                         'non-None gst_pct (caller must resolve or HOLD).')
    if gst_registered:
        gst_full = gross_referral * (gst_pct / HUNDRED)
        gst = _q(gst_full)
    else:
        gst_full = Decimal('0')
        gst = Decimal('0.00')
    tds_full = gross_referral * (tds_pct / HUNDRED)
    final_full = gross_referral + gst_full
    net_full = final_full - tds_full
    return {
        'gst_amount': gst,
        'final_referral': _q(final_full),
        'tds_amount': _q(tds_full),
        'net_payable': _q(net_full),
    }


def compute_amounts(net_premium: Decimal, referral_rate: Decimal,
                    tds_pct: Decimal, gst_pct: Decimal,
                    gst_registered: bool) -> dict:
    """Pure: the full candidate chain on validated Decimal inputs. Percentages
    are in percent units (18 == 18%). The grid referral rate is INCLUSIVE of
    GST on the net premium, so the ex-GST base divides it back out by
    (1 + gst_pct/100) - this applies to EVERY partner (G1). Round-at-END
    (finance D-1, option (a)): the gross is carried at FULL precision into the
    back-half, and each stored figure - gross included - is quantized to paise
    HALF_UP from its OWN full-precision value (never from already-rounded
    parts). gst_pct is REQUIRED (the divisor always needs it);
    calculate_for_policy HOLDs before reaching here when it is None."""
    if gst_pct is None:
        raise ValueError('compute_amounts: gst_pct is required - the grid rate '
                         'is GST-inclusive and the base divides by '
                         '(1 + gst_pct/100) (caller must resolve or HOLD).')
    gross_full = (net_premium * (referral_rate / HUNDRED)
                  / (Decimal(1) + gst_pct / HUNDRED))
    back = compute_from_gross(gross_full, tds_pct, gst_pct, gst_registered)
    return {'gross_referral': _q(gross_full), **back}


# ---------------------------------------------------------------------------
# Orchestration: HOLD gating -> resolve -> compute
# ---------------------------------------------------------------------------

def calculate_for_policy(policy, as_of=None, config=None) -> CalcResult:
    """Resolve config + rate for one policy and compute, or route to HOLD.
    `as_of` defaults to the policy issue date (fallback start date); with no
    date at all the version to apply is unknown -> HOLD (never guess). Rates
    resolve via the D2 dimensional grid ONLY (rate_resolver.resolve_rate,
    ACTIVE versions); the transaction-type gate (GAP-S1h) runs FIRST."""
    partner = policy.partner

    # 1. MOTOR RELEASED (2026-08-31, s107, Tanish's recorded go - ledger
    #    follow-on 12; the flat product==MOTOR hold stood here from s6 to
    #    s107). Motor now flows the SAME path as every product: the
    #    resolver derives its row/category (motor_vehicle_rows +
    #    grid_name_maps, holding per-gap with the gap named), and step 8
    #    below gates the OD/TP BASIS against the versioned MotorBasisRule
    #    matrix before any money math - the cell's stored basis and the
    #    matrix must AGREE, and an OD base must actually exist. A wrong
    #    or underivable anything still HOLDs; it just no longer holds for
    #    merely being motor.

    # 2. TRANSACTION-TYPE GATE (GAP-S1h; finance C6 + s24-2.9, approved
    #    2026-07-13). Unrecognised (incl. 'Top Up' and blank) -> HOLD:
    #    a code-change could be hiding behind an unreadable token, and a
    #    guessed FRESH would pay where finance pays NIL.
    tx = normalize.normalize_transaction_type(policy.plan_type)
    if tx is None:
        return _hold('Unrecognised transaction/plan type %r - not one of '
                     '%s (GAP-S1h); a code-change first-year pays NIL, so '
                     'an unreadable type is never guessed into a paying '
                     'member.' % ((policy.plan_type or '')[:60],
                                  list(normalize.TRANSACTION_TYPES)))

    # 3. Renewal-hold: the 50/50 release split has no data home yet
    #    (GAP-S1b). Hold the whole figure rather than release a wrong part.
    if partner.renewal_hold_flag and tx == normalize.TRANSACTION_RENEWAL:
        return _hold('Renewal 50/50 release/hold not yet modelled '
                     '(GAP-S1b) - held pending the partial-payout structure.')

    # 4. A cycle date is needed to resolve the correct config/grid version.
    as_of = as_of or policy.issue_date or policy.start_date
    if as_of is None:
        return _hold('No policy issue/start date - cannot resolve the config '
                     'and grid version to apply.')

    # 5. Net premium must be a usable base.
    if policy.net_premium is None or policy.net_premium < 0:
        return _hold('Net premium missing or negative - cannot compute a '
                     'referral base.')

    # 6. Config: TDS % (by basis) and GST %. Any missing value is a HOLD,
    #    never a default. The partner tier is NO LONGER a config lookup - it
    #    is baked into the per-slab grid rate (G2).
    if config is None:
        config = resolve_config(as_of)

    tds_pct = config.tds_pct.get(partner.tds_basis)
    if tds_pct is None:
        return _hold('No TDS %% configured for tds_basis=%s on-or-before '
                     '%s.' % (partner.tds_basis, as_of))

    # GST % is required for EVERY partner: the grid rate is GST-inclusive,
    # so the ex-GST base always divides by (1 + gst%) (G1). A non-registered
    # partner still needs the divisor (they simply get no GST added back).
    if config.gst_pct is None:
        return _hold('No GST %% configured on-or-before %s - required for the '
                     'GST-inclusive grid-rate divisor (the referral rate is '
                     'inclusive of GST on net premium).' % (as_of,))

    # 6b. A negative TDS/GST is a data-entry error, never a valid blessed
    #     value - it would produce a NEGATIVE payout as CALCULATED, or break
    #     the divisor (gst% <= -100). HOLD naming the culprit (NO SILENT
    #     WRONG PAYOUT); belt to the DB value>=0 constraints. Zero is legal.
    for label, val in (('TDS %', tds_pct), ('GST %', config.gst_pct)):
        if val is not None and val < 0:
            return _hold('Negative %s (%s) - refusing to compute a negative '
                         'payout; correct the config value.' % (label, val))

    # 7. The rate. CODE_CHANGE forces an EXPLICIT NIL (rate 0 with
    #    provenance - finance C6: the first year of a renewal pays NIL for
    #    ANY product); everything else resolves via the D2 dimensional grid.
    if tx == normalize.TRANSACTION_CODE_CHANGE:
        rate_used = Decimal('0.00')
        rate_cell = None
        cell_basis = None   # forced NIL resolves no cell; the motor basis
        #                     gate below still runs (rate 0 x any base = 0,
        #                     but an underivable basis must still surface)
        applied = {
            'transaction_gate': {
                'transaction_type': str(normalize.TRANSACTION_CODE_CHANGE),
                'outcome': 'FORCE_NIL',
                'authority': ('GAP-S1h; finance C6 + s24-2.9 (approved '
                              '2026-07-13): a code-change first-year '
                              'renewal pays NIL for ANY product'),
            }}
    else:
        # Imported lazily: rate_resolver reads engine.resolve_config, so a
        # top-level mutual import would be a cycle. The resolver is the
        # SINGLE rate-selection source (D2 ACTIVE versions only).
        from core import rate_resolver
        resolution = rate_resolver.resolve_rate(policy, as_of=as_of,
                                                config=config)
        if resolution.is_hold:
            # AUD-2ND-004 (s107 follow-on 54, seam (a) sign-off recorded in
            # the ledger): the category rides its OWN field. It used to be
            # flattened into the reason as '[VERSION] ...' and the whole
            # string truncated at 500 - so nothing downstream could read the
            # category back, and a long reason lost its TAIL while keeping a
            # label no human asked for. The reason text is unchanged apart
            # from losing that prefix.
            return _hold(resolution.hold_reason[:500],
                         applied_rules=resolution.applied_rules,
                         category=resolution.hold_category or '')
        if (resolution.basis != str(models.RateBasis.NET)
                and policy.product != models.ProductLine.MOTOR):
            # Defence in depth: OD basis is motor-only - a non-NET basis
            # on any OTHER product reaching money math means data/code
            # drift, never multiply net by an OD rate. Motor's basis is
            # gated below against the versioned matrix (s107 release).
            return _hold('Resolved basis %r is not NET on product %s - '
                         'the OD basis is motor-only; refusing to '
                         'compute.' % (resolution.basis, policy.product),
                         applied_rules=resolution.applied_rules)
        if resolution.rate < 0:
            return _hold('Negative resolved rate (%s) - refusing to '
                         'compute a negative payout.' % resolution.rate,
                         applied_rules=resolution.applied_rules)
        rate_used = resolution.rate
        rate_cell = resolution.cell
        cell_basis = resolution.basis
        applied = dict(resolution.applied_rules or {})
    applied['transaction_type'] = str(tx)

    # 8. The referral BASE (s107 motor release; Tanish's recorded go).
    #    NET premium for every product - except a motor row whose basis is
    #    OD, which multiplies the rate by od_amount (finance 1.3, approved
    #    s24). THREE gates before any motor money math, each a HOLD with
    #    the gap named, never a guess:
    #      (a) the policy's matrix cell (vehicle type x policy type) must
    #          derive through the declared maps;
    #      (b) the versioned MotorBasisRule matrix must carry that cell;
    #      (c) the GRID CELL's own stored basis must AGREE with the
    #          matrix - a disagreement means the book and the config have
    #          diverged, and no side is silently trusted.
    base = policy.net_premium
    if policy.product == models.ProductLine.MOTOR:
        vt, pt, why = motor_vehicle_rows.derive_matrix_cell(policy)
        if vt is None:
            return _hold('Motor basis underivable: %s' % why,
                         applied_rules=applied)
        matrix_basis, why = motor_basis.resolve_motor_basis(vt, pt, as_of)
        if matrix_basis is None:
            return _hold('Motor basis: %s' % why, applied_rules=applied)
        matrix_basis = str(matrix_basis)
        if rate_cell is not None and cell_basis != matrix_basis:
            return _hold('Motor basis DISAGREEMENT: the grid cell stores '
                         'basis %r but the MotorBasisRule matrix says %r '
                         'for (%s, %s) - the book and the config have '
                         'diverged; neither side is silently trusted.'
                         % (cell_basis, matrix_basis, vt, pt),
                         applied_rules=applied)
        base_field = 'net_premium'
        if matrix_basis == str(models.RateBasis.OD):
            # <= 0: a zero OD on an OD-basis row is a data blank, and a
            # zero base would mint an all-zero CALCULATED record - the
            # zero-that-looks-finished class (AUD-E1-002), held instead.
            if policy.od_amount is None or policy.od_amount <= 0:
                return _hold('OD-basis motor policy with no usable '
                             'od_amount - the rate multiplies the OD '
                             'premium (finance 1.3); never falls back to '
                             'net premium.', applied_rules=applied)
            # Refuter s107 (REAL, measured on the live book): 3 July
            # policies store od_amount = net_premium x 1.18 - the
            # GST-INCLUSIVE figure (one exact to the paise) - and pricing
            # on it overstates the payout (Rs 742.46 across the three).
            # An EX-GST OD component can never exceed the net premium it
            # is part of (46 of 49 July 4W rows satisfy od <= net; the
            # sibling OD-only rows store od == net), so od > net is a
            # data-spelling defect, held naming both figures - zero July
            # false positives, measured before this gate was written.
            # D-79 (finance, 2026-10-06, the third time of asking and this
            # time to the sentence carrying the Rs 742.46): those three pay
            # on the sheet's OD as it stands. So the hold has ONE way out -
            # finance's recorded word ON THE POLICY that this stored OD is
            # the base (policy_facts.OD_BASE_CONFIRMED, which must equal the
            # stored od_amount: a confirmation on a since-changed figure
            # confirms nothing). Unrecorded, it holds exactly as before.
            od_above_net = (policy.net_premium is not None
                            and policy.od_amount > policy.net_premium)
            if od_above_net and not policy_facts.od_base_confirmed(policy):
                return _hold('OD-basis motor policy whose od_amount (%s) '
                             'EXCEEDS its net premium (%s) - an ex-GST OD '
                             'component cannot exceed the net premium it '
                             'is part of; the stored OD looks '
                             'GST-inclusive. Held, never priced on an '
                             'inflated base. If finance confirms it pays '
                             'on that OD, record it (confirm_policy_fact.py '
                             '--fact od_base_confirmed) and re-run.'
                             % (policy.od_amount, policy.net_premium),
                             applied_rules=applied)
            base = policy.od_amount
            base_field = 'od_amount'
        applied['motor_basis'] = {
            'vehicle_type': vt, 'policy_type': pt, 'basis': matrix_basis,
            'base_field': base_field, 'base': str(base),
            'authority': 'finance 1.3 (2026-07-11), approved s24; '
                         'MotorBasisRule versioned config'}
        if (base_field == 'od_amount' and policy.net_premium is not None
                and base > policy.net_premium):
            # Only reachable through the recorded confirmation above; the
            # figure carries where its unusual base came from.
            applied['motor_basis']['od_above_net'] = (
                'paid on the stored OD (%s), above the net premium (%s), by '
                "finance's recorded confirmation (D-79)"
                % (base, policy.net_premium))

    # 8b. Compute the candidate chain (the blessed formula; `base` is net
    #     premium everywhere except the motor OD rows gated above).
    amounts = compute_amounts(
        net_premium=base,
        referral_rate=rate_used,
        tds_pct=tds_pct,
        gst_pct=config.gst_pct,
        gst_registered=partner.gst_registered,
    )
    return CalcResult(
        status=models.CommissionStatus.CALCULATED,
        rate_cell=rate_cell,
        applied_rules=applied,
        rate_used=rate_used,
        tds_pct=tds_pct,
        **amounts,
    )


def record_commission(policy, as_of=None, config=None):
    """Compute and PERSIST the result onto the policy's CommissionRecord
    (create or update). A HOLD writes NULL money + the reason (plus the
    resolver's applied_rules provenance when it got that far); a CALCULATED
    writes the full money set + snapshots + D2 provenance (rate_cell /
    applied_rules; the legacy rate_grid FK is cleared - it survives only on
    untouched historical rows). The DB CheckConstraint
    (commissionrecord_calculated_money_present) rejects any partial shape."""
    result = calculate_for_policy(policy, as_of=as_of, config=config)
    defaults = dict(
        rate_grid=result.rate_grid,
        rate_cell=result.rate_cell,
        applied_rules=result.applied_rules,
        rate_used=result.rate_used,
        gross_referral=result.gross_referral,
        gst_amount=result.gst_amount,
        final_referral=result.final_referral,
        tds_pct=result.tds_pct,
        tds_amount=result.tds_amount,
        net_payable=result.net_payable,
        status=result.status,
        hold_reason=result.hold_reason,
        hold_category=result.hold_category,
    )
    obj, _created = models.CommissionRecord.objects.update_or_create(
        policy=policy, defaults=defaults)
    return obj


# --- END OF THE FROZEN COMPUTE REGION (scripts/freeze_region.py) ---------
# Widened here s107 follow-on 54 (AUD-A3-001 branch 1), under Tanish's
# seam-(a) go recorded in the ledger for this session. The region used to
# stop at record_commission's SIGNATURE, so the mapping above - which
# computed value lands in which stored column - was outside every hash:
# swapping net_payable for final_referral would have kept the formula
# correct, kept the freeze green, and paid every partner the pre-TDS
# figure. Nothing may be added below this line and treated as unfrozen;
# put it above the region's start anchor, or in another module.
