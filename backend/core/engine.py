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

CANDIDATE (design-first re-bless, session 20, seam (a) - NOT frozen, NOT yet
finance-blessed). Two corrections vs the earlier formula, proven RED->GREEN
behind golden fixtures only:
  G1 - the grid referral rate is INCLUSIVE of GST on the net premium, so the
       ex-GST base divides it back out: base = net x rate / (1 + gst%). The
       divisor is CONFIG-DERIVED from the resolved GST% (never a 1.18 literal)
       and applies to EVERY partner - a non-GST-registered partner receives the
       base with NO GST re-added (about gst% below the headline grid rate).
       gst% is therefore REQUIRED for all partners; a missing GST% is a HOLD.
  G2 - the partner tier (85% / 70% slab) is BAKED INTO the per-partner-type
       grid: each partner type reads its own grid and the grid cell IS the
       final referral rate. There is NO separate x tier factor (it would
       double-count). The vestigial TIER_PCT engine path is retired.
The bless/freeze + the real dimensional grid load are a later finance-gated
sprint (docs/SPRINT_ENGINE_REBLESS_PLAN.md; RATE_GRID_MODEL_DESIGN.md).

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

SCOPE (Sprint 1, user-locked): Health / Life / SME / Travel. MOTOR is
deferred to HOLD until finance signs off the OD/TP basis matrix (OQ-8).
The renewal-only 50/50 release split has no data home yet (GAP-S1b); a
renewal for a renewal-hold partner routes to HOLD.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from core import models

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
# Referral-rate resolution (reuses the existing RateGrid; full grid upload /
# banding is Sprint 2). Ambiguity is a HOLD, never an arbitrary pick.
# ---------------------------------------------------------------------------

def resolve_rate_rows(policy, as_of):
    """Active RateGrid rows matching this policy at the latest effective
    month on-or-before `as_of`. Returns a list: 0 = not found, 1 = resolved,
    >1 = ambiguous (both are HOLD conditions upstream)."""
    qs = models.RateGrid.objects.filter(
        is_archived=False,
        product=policy.product,
        segment=policy.segment,
        insurer=policy.insurer,
        partner_type=policy.partner.partner_type,
        effective_month__lte=as_of,
    )
    latest = qs.order_by('-effective_month').values_list(
        'effective_month', flat=True).first()
    if latest is None:
        return []
    return list(qs.filter(effective_month=latest))


# ---------------------------------------------------------------------------
# Result of a calculation - mirrors the CommissionRecord money/snapshot fields
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CalcResult:
    status: str
    hold_reason: str = ''
    rate_grid: object = None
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


def _hold(reason) -> CalcResult:
    return CalcResult(status=models.CommissionStatus.HOLD, hold_reason=reason)


def _q(value: Decimal) -> Decimal:
    """Quantize to paise, HALF_UP."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def is_renewal(policy) -> bool:
    """Renewal signal = the source 'Plan Type' column (Fresh / Renewal /
    Top Up). Matched case-insensitively."""
    return (policy.plan_type or '').strip().lower() == 'renewal'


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
    date at all the version to apply is unknown -> HOLD (never guess)."""
    partner = policy.partner

    # 1. Motor is out of Sprint 1 scope until the OD/TP basis matrix is
    #    signed off by finance (OQ-8). Never guess a basis.
    if policy.product == models.ProductLine.MOTOR:
        return _hold('Motor OD/TP basis matrix awaiting finance sign-off '
                     '(OQ-8) - motor is out of Sprint 1 scope.')

    # 2. Renewal-hold: the 50/50 release split has no data home yet
    #    (GAP-S1b). Hold the whole figure rather than release a wrong part.
    if partner.renewal_hold_flag and is_renewal(policy):
        return _hold('Renewal 50/50 release/hold not yet modelled '
                     '(GAP-S1b) - held pending the partial-payout structure.')

    # 3. A cycle date is needed to resolve the correct config/grid version.
    as_of = as_of or policy.issue_date or policy.start_date
    if as_of is None:
        return _hold('No policy issue/start date - cannot resolve the config '
                     'and grid version to apply.')

    # 4. Net premium must be a usable base.
    if policy.net_premium is None or policy.net_premium < 0:
        return _hold('Net premium missing or negative - cannot compute a '
                     'referral base.')

    # 5. Referral rate from the grid; not-found or ambiguous both HOLD.
    rows = resolve_rate_rows(policy, as_of)
    if len(rows) == 0:
        return _hold('No active referral-grid rate for '
                     'product=%s segment=%s insurer=%s partner_type=%s '
                     'on-or-before %s.' % (
                         policy.product, policy.segment, policy.insurer,
                         partner.partner_type, as_of))
    if len(rows) > 1:
        return _hold('Ambiguous referral-grid match (%d active rows) for '
                     'product=%s segment=%s insurer=%s partner_type=%s - '
                     'resolve before calculating.' % (
                         len(rows), policy.product, policy.segment,
                         policy.insurer, partner.partner_type))
    rate_grid = rows[0]

    # 6. Config: TDS % (by basis) and GST %. Any missing value is a HOLD,
    #    never a default. The partner tier is NO LONGER a config lookup - it is
    #    baked into the per-partner-type grid rate (G2, candidate re-bless).
    if config is None:
        config = resolve_config(as_of)

    tds_pct = config.tds_pct.get(partner.tds_basis)
    if tds_pct is None:
        return _hold('No TDS %% configured for tds_basis=%s on-or-before '
                     '%s.' % (partner.tds_basis, as_of))

    # GST % is required for EVERY partner now: the grid rate is GST-inclusive,
    # so the ex-GST base always divides by (1 + gst%) (G1). A non-registered
    # partner still needs the divisor (they simply get no GST added back).
    if config.gst_pct is None:
        return _hold('No GST %% configured on-or-before %s - required for the '
                     'GST-inclusive grid-rate divisor (the referral rate is '
                     'inclusive of GST on net premium).' % (as_of,))

    # 6b. A negative rate/TDS/GST is a data-entry error, never a valid blessed
    #     value. It would silently produce a NEGATIVE payout as CALCULATED - a
    #     wrong figure masquerading as correct (a gst% <= -100 would also break
    #     the divisor). Route to HOLD naming the culprit (NO SILENT WRONG
    #     PAYOUT). Belt to the DB rate>=0 / value>=0 constraints, which stop bad
    #     config at the source. Zero is allowed: an explicit 0% rate yields an
    #     explicit 0.00 payout, not a fabricated number.
    negative = [
        ('referral rate', rate_grid.rate),
        ('TDS %', tds_pct),
        ('GST %', config.gst_pct),
    ]
    for label, val in negative:
        if val is not None and val < 0:
            return _hold('Negative %s (%s) - refusing to compute a negative '
                         'payout; correct the grid/config value.' % (
                             label, val))

    # 7. Compute the candidate chain.
    amounts = compute_amounts(
        net_premium=policy.net_premium,
        referral_rate=rate_grid.rate,
        tds_pct=tds_pct,
        gst_pct=config.gst_pct,
        gst_registered=partner.gst_registered,
    )
    return CalcResult(
        status=models.CommissionStatus.CALCULATED,
        rate_grid=rate_grid,
        rate_used=rate_grid.rate,
        tds_pct=tds_pct,
        **amounts,
    )


def record_commission(policy, as_of=None, config=None):
    """Compute and PERSIST the result onto the policy's CommissionRecord
    (create or update). A HOLD writes NULL money + the reason; a CALCULATED
    writes the full money set + snapshots. The DB CheckConstraint
    (commissionrecord_calculated_money_present) rejects any partial shape."""
    result = calculate_for_policy(policy, as_of=as_of, config=config)
    defaults = dict(
        rate_grid=result.rate_grid,
        rate_used=result.rate_used,
        gross_referral=result.gross_referral,
        gst_amount=result.gst_amount,
        final_referral=result.final_referral,
        tds_pct=result.tds_pct,
        tds_amount=result.tds_amount,
        net_payable=result.net_payable,
        status=result.status,
        hold_reason=result.hold_reason,
    )
    obj, _created = models.CommissionRecord.objects.update_or_create(
        policy=policy, defaults=defaults)
    return obj
