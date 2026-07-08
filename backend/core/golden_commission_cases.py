"""Golden commission cases (Sprint 1) - the proof the engine is correct.

TWO tiers, both committed as fixtures:

1. SYNTHETIC_CASES - the COMPLETE candidate chain (net premium -> rate
   / (1 + GST%) -> gross[base] -> +GST -> final -> -TDS -> net) with inputs
   chosen so every figure lands on an exact paise, hand-computed and
   independently triple-checked. These prove the engine implements the
   session-20 candidate formula exactly (grid rate GST-inclusive; the partner
   tier baked into the per-type grid rate, NO separate factor), and drive the
   RED/GREEN ladder. NO client data - fully synthetic.

2. REAL_BACKHALF_ANCHORS - single-policy (Sheet4 count==1) amounts lifted
   READ-ONLY from the real May-2026 Master Payout pivot, then DE-IDENTIFIED:
   amounts only, NO partner / customer / policy identity. They prove the
   engine's back-half (GST / final / TDS / net from a given gross) reproduces
   BeyondSure's actual spreadsheet - the REAL numbers are the oracle, not the
   engine's own formula. Regenerate with scripts/extract_goldens.py; the raw
   24 MB workbook stays gitignored (seam (c)).

Provenance note (honesty): the source workbook's per-policy computed columns
are formulas with no cached values (many are #REF!), so clean per-policy
(net, rate, gross) triples are NOT extractable. The FRONT half (net x rate
/ (1 + GST%)) is therefore asserted from the finance-confirmed formula; the
BACK half is anchored to real figures here. The formula is a CANDIDATE
(design-first re-bless): not finance-blessed or frozen yet, proven behind
these fixtures only. The exact grid rates remain finance-sign-off-gated (the
engine is config-driven, so blessing = loading grids + config, not editing
code).
"""
from decimal import Decimal


# --- Tier 1: synthetic full-chain (exact paise) --------------------------
# Fields map to the model choice VALUES (single source: core.models); the
# tests assert each is a valid member before use.
SYNTHETIC_CASES = [
    dict(
        label='health / Type1 / org(2% TDS) / GST-registered(18%)',
        product='HEALTH', partner_type='TYPE_1', tds_basis='ORGANISATION',
        gst_registered=True,
        net_premium=Decimal('118000.00'), referral_rate=Decimal('15.0000'),
        gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('2.00'),
        # base = 118000 * 15% / 1.18 = 15000.00 exactly (GST-inclusive divisor)
        expected=dict(
            gross_referral=Decimal('15000.00'),
            gst_amount=Decimal('2700.00'),
            final_referral=Decimal('17700.00'),
            tds_amount=Decimal('300.00'),
            net_payable=Decimal('17400.00')),
    ),
    dict(
        label='life / Type2 / individual(1% TDS) / GST-registered(18%)',
        product='LIFE', partner_type='TYPE_2', tds_basis='INDIVIDUAL',
        gst_registered=True,
        net_premium=Decimal('59000.00'), referral_rate=Decimal('20.0000'),
        gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('1.00'),
        # base = 59000 * 20% / 1.18 = 10000.00 exactly
        expected=dict(
            gross_referral=Decimal('10000.00'),
            gst_amount=Decimal('1800.00'),
            final_referral=Decimal('11800.00'),
            tds_amount=Decimal('100.00'),
            net_payable=Decimal('11700.00')),
    ),
    dict(
        label='sme / Type1 / org(2% TDS) / NON-GST-registered (base only)',
        product='SME', partner_type='TYPE_1', tds_basis='ORGANISATION',
        gst_registered=False,
        net_premium=Decimal('118000.00'), referral_rate=Decimal('10.0000'),
        # gst_pct still required (the grid rate is GST-inclusive, so the
        # divisor applies even for a non-registered partner - who then simply
        # receives the base with NO GST added back).
        gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('2.00'),
        # base = 118000 * 10% / 1.18 = 10000.00 exactly; no GST re-added.
        expected=dict(
            gross_referral=Decimal('10000.00'),
            gst_amount=Decimal('0.00'),
            final_referral=Decimal('10000.00'),
            tds_amount=Decimal('200.00'),
            net_payable=Decimal('9800.00')),
    ),
    dict(
        label='travel / Type2 / individual(1% TDS) / GST-registered(18%)',
        product='TRAVEL', partner_type='TYPE_2', tds_basis='INDIVIDUAL',
        gst_registered=True,
        net_premium=Decimal('11800.00'), referral_rate=Decimal('25.0000'),
        gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('1.00'),
        # base = 11800 * 25% / 1.18 = 2500.00 exactly
        expected=dict(
            gross_referral=Decimal('2500.00'),
            gst_amount=Decimal('450.00'),
            final_referral=Decimal('2950.00'),
            tds_amount=Decimal('25.00'),
            net_payable=Decimal('2925.00')),
    ),
    dict(
        # Non-round inputs: exercises HALF_UP rounding at the /(1+GST%) divisor,
        # at GST, and at TDS.
        label='health / Type1 / org(2% TDS) / GST-reg / ROUNDING edge',
        product='HEALTH', partner_type='TYPE_1', tds_basis='ORGANISATION',
        gst_registered=True,
        net_premium=Decimal('12345.67'), referral_rate=Decimal('17.5000'),
        gst_pct=Decimal('18.0000'),
        tds_pct=Decimal('2.00'),
        # base = 12345.67 * 17.5% / 1.18 = 1830.9256... -> HALF_UP 1830.93
        expected=dict(
            gross_referral=Decimal('1830.93'),
            gst_amount=Decimal('329.57'),         # 1830.93*18% = 329.5674
            final_referral=Decimal('2160.50'),
            tds_amount=Decimal('36.62'),          # 1830.93*2%  = 36.6186
            net_payable=Decimal('2123.88')),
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
