"""Golden commission cases (Sprint 1) - the proof the engine is correct.

TWO tiers, both committed as fixtures:

1. SYNTHETIC_CASES - the COMPLETE blessed chain (net premium -> rate -> tier
   -> gross -> +GST -> final -> -TDS -> net) with inputs chosen so every
   figure lands on an exact paise, hand-computed. These prove the engine
   implements PROPOSAL section 5 / SPRINT_1_PLAN section 1 exactly, and drive
   the RED/GREEN ladder. NO client data - fully synthetic.

2. REAL_BACKHALF_ANCHORS - single-policy (Sheet4 count==1) amounts lifted
   READ-ONLY from the real May-2026 Master Payout pivot, then DE-IDENTIFIED:
   amounts only, NO partner / customer / policy identity. They prove the
   engine's back-half (GST / final / TDS / net from a given gross) reproduces
   BeyondSure's actual spreadsheet - the REAL numbers are the oracle, not the
   engine's own formula. Regenerate with scripts/extract_goldens.py; the raw
   24 MB workbook stays gitignored (seam (c)).

Provenance note (honesty): the source workbook's per-policy computed columns
are formulas with no cached values (many are #REF!), so clean per-policy
(net, rate, gross) triples are NOT extractable. The FRONT half (net x rate x
tier) is therefore asserted from SPEC; the BACK half is anchored to real
figures here. The exact rates/formula remain finance-sign-off-gated (the
engine is config-driven, so blessing = setting config, not editing code).
"""
from decimal import Decimal


# --- Tier 1: synthetic full-chain (exact paise) --------------------------
# Fields map to the model choice VALUES (single source: core.models); the
# tests assert each is a valid member before use.
SYNTHETIC_CASES = [
    dict(
        label='health / Type1(70%) / org(2% TDS) / GST-registered(18%)',
        product='HEALTH', partner_type='TYPE_1', tds_basis='ORGANISATION',
        gst_registered=True,
        net_premium=Decimal('100000.00'), referral_rate=Decimal('15.0000'),
        tier_pct=Decimal('70.00'), gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('2.00'),
        expected=dict(
            gross_referral=Decimal('10500.00'),
            gst_amount=Decimal('1890.00'),
            final_referral=Decimal('12390.00'),
            tds_amount=Decimal('210.00'),
            net_payable=Decimal('12180.00')),
    ),
    dict(
        label='life / Type2(85%) / individual(1% TDS) / GST-registered(18%)',
        product='LIFE', partner_type='TYPE_2', tds_basis='INDIVIDUAL',
        gst_registered=True,
        net_premium=Decimal('50000.00'), referral_rate=Decimal('20.0000'),
        tier_pct=Decimal('85.00'), gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('1.00'),
        expected=dict(
            gross_referral=Decimal('8500.00'),
            gst_amount=Decimal('1530.00'),
            final_referral=Decimal('10030.00'),
            tds_amount=Decimal('85.00'),
            net_payable=Decimal('9945.00')),
    ),
    dict(
        label='sme / Type1(70%) / org(2% TDS) / NON-GST(0 GST)',
        product='SME', partner_type='TYPE_1', tds_basis='ORGANISATION',
        gst_registered=False,
        net_premium=Decimal('200000.00'), referral_rate=Decimal('10.0000'),
        tier_pct=Decimal('70.00'), gst_pct=None,
        tds_pct=Decimal('2.00'),
        expected=dict(
            gross_referral=Decimal('14000.00'),
            gst_amount=Decimal('0.00'),
            final_referral=Decimal('14000.00'),
            tds_amount=Decimal('280.00'),
            net_payable=Decimal('13720.00')),
    ),
    dict(
        label='travel / Type2(85%) / individual(1% TDS) / GST-registered(18%)',
        product='TRAVEL', partner_type='TYPE_2', tds_basis='INDIVIDUAL',
        gst_registered=True,
        net_premium=Decimal('8000.00'), referral_rate=Decimal('25.0000'),
        tier_pct=Decimal('85.00'), gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('1.00'),
        expected=dict(
            gross_referral=Decimal('1700.00'),
            gst_amount=Decimal('306.00'),
            final_referral=Decimal('2006.00'),
            tds_amount=Decimal('17.00'),
            net_payable=Decimal('1989.00')),
    ),
    dict(
        # Non-round inputs: exercises HALF_UP rounding at gross AND at TDS.
        label='health / Type1(70%) / org(2% TDS) / GST-reg / ROUNDING edge',
        product='HEALTH', partner_type='TYPE_1', tds_basis='ORGANISATION',
        gst_registered=True,
        net_premium=Decimal('12345.67'), referral_rate=Decimal('17.5000'),
        tier_pct=Decimal('70.00'), gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('2.00'),
        expected=dict(
            gross_referral=Decimal('1512.34'),   # 1512.344575 -> HALF_UP
            gst_amount=Decimal('272.22'),         # 272.2212    -> HALF_UP
            final_referral=Decimal('1784.56'),
            tds_amount=Decimal('30.25'),          # 30.2468     -> HALF_UP
            net_payable=Decimal('1754.31')),
    ),
]


# --- Tier 2: real de-identified back-half anchors (amounts only) ----------
# From May-2026 Master Payout Sheet4 (partner-level pivot), rows with
# count==1 (a single real policy, so no aggregate rounding). Identity-free.
# All observed at TDS 2% (organisation); GST 18% where registered, else 0.
REAL_BACKHALF_ANCHORS = [
    dict(gross_referral=Decimal('139.1695'), gst_registered=True,
         gst_pct=Decimal('18'), tds_pct=Decimal('2'),
         real_gst=Decimal('25.0505'), real_tds=Decimal('2.7834'),
         real_net=Decimal('161.4366')),
    dict(gross_referral=Decimal('944.7458'), gst_registered=True,
         gst_pct=Decimal('18'), tds_pct=Decimal('2'),
         real_gst=Decimal('170.0542'), real_tds=Decimal('18.8949'),
         real_net=Decimal('1095.9051')),
    dict(gross_referral=Decimal('1596.9915'), gst_registered=False,
         gst_pct=None, tds_pct=Decimal('2'),
         real_gst=Decimal('0.0000'), real_tds=Decimal('31.9398'),
         real_net=Decimal('1565.0517')),
    dict(gross_referral=Decimal('525.1271'), gst_registered=False,
         gst_pct=None, tds_pct=Decimal('2'),
         real_gst=Decimal('0.0000'), real_tds=Decimal('10.5025'),
         real_net=Decimal('514.6246')),
    dict(gross_referral=Decimal('2013.3559'), gst_registered=False,
         gst_pct=None, tds_pct=Decimal('2'),
         real_gst=Decimal('0.0000'), real_tds=Decimal('40.2671'),
         real_net=Decimal('1973.0888')),
]

# The engine rounds every stored figure to paise; the source sheet keeps full
# float precision. Back-half anchors therefore agree to within ONE PAISE, not
# exactly (GAP-S1d). Synthetic cases, chosen to land on exact paise, assert
# equality with no tolerance.
ANCHOR_TOLERANCE = Decimal('0.01')
