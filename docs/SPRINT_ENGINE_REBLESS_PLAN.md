# Sprint plan - ENGINE RE-BLESS (seam (a)) + motor + freeze

> Executor brief for the NEXT chat. Finance signed off the commission formula
> and the motor OD/TP basis matrix (Pooja Shedge email, 2026-07-06), and the
> blessed formula DIFFERS from what engine.py currently computes. This sprint
> updates the BLESSED CALCULATION LOGIC to match, seeds real CalcConfig, proves
> it RED/GREEN against the real Master Payout sheet, then FREEZES the engine.
> One sprint per chat. Read WORKLOG section 0 + git log -3 FIRST.

## 0. Drift stamp + first step (FM-9)

- Authored at HEAD **9fc8382** (session 10).
- FIRST executor step, before anything else:
  `git diff --stat 9fc8382..HEAD -- backend/core/engine.py backend/core/models.py backend/core/golden_commission_cases.py`
  ANY change to those since 9fc8382 is a STOP - re-read before proceeding.
- Re-read this plan against the live code (this is a plan, a CLAIM until
  re-verified): re-open engine.py compute_amounts / calculate_for_policy and
  confirm the current behavior described in section 3 still holds.

## 1. Seam + sign-off gate (NON-NEGOTIABLE)

- This is **seam (a) BLESSED CALCULATION LOGIC** - it moves real money.
  RE-CONFIRM explicit seam-(a) sign-off from the user at session start (the
  every-session rule). Do NOT edit engine.py until confirmed.
- NOTHING ships without RED/GREEN proof against the REAL source-sheet numbers
  (a blessed number moves real money; a change lands with red-green proof
  against the source sheets - CLAUDE.md).
- After the change is GREEN + blessed, PIN it: `scripts/freeze_region.py` on
  engine.py + wire the freeze into preship (the freeze was READY but DEFERRED
  in session 6 precisely because the formula was not yet finance-blessed - now
  it is).

## 2. What finance blessed (Pooja Shedge, 2026-07-06 - verbatim intent)

Commission formula:
```
Gross Referral = Net Premium x Referral Rate (from grid) / 1.18
                 (annotated: "rate without GST is calculated here")
GST            = Gross Referral x 18%        (GST-registered partners ONLY)
Referral Fees  = Gross Referral + GST
TDS            = Gross Referral x TDS %      (on the GROSS referral, BEFORE GST)
Net Payable    = (Gross Referral + GST) - TDS
```
Motor OD/TP basis matrix - the "amount taken for calculation" (the premium
figure fed in as the base):
```
Vehicle category   | Bundle | OD  | Package (Comp) | TP
Pvt Car            | OD     | OD  | OD             | Net
Two-Wheeler        | Net    | Net | Net            | Net
Commercial Vehicle | Net    | Net | Net            | Net
MISD / PCV         | Net    | Net | Net            | Net
```
Reading: OD = use od_amount; Net = use net_premium. Only Pvt Car non-TP uses
OD; every other category (and Pvt Car TP) uses Net premium.

## 3. Current engine vs finance - the DELTA to close

engine.py `compute_amounts` (HEAD 9fc8382, ~line 184) currently does:
```
gross = net_premium x (rate/100) x (tier_pct/100)     # NO /1.18; HAS x tier
gst   = gross x gst%   (if gst_registered, else 0.00)  # MATCHES finance
final = gross + gst                                     # MATCHES finance
tds   = gross x tds%   (on gross, before GST)           # MATCHES finance
net   = final - tds                                     # MATCHES finance
```
MATCHES (keep): GST-on-gross-if-registered; TDS on gross before GST; Net =
(gross+GST) - TDS. (The last also re-confirms recon's net_payable out>in basis.)

TWO MATERIAL GAPS to fix:
- **G1 - the `/1.18` divisor**: finance divides the grid-rate product by 1.18
  (grid rates are quoted GST-INCLUSIVE; strip GST to get the base, then re-add
  18% only for registered partners). engine.py has NO /1.18. ADD it.
- **G2 - the partner-tier factor**: engine multiplies `x tier_pct` (70/85%) as
  a SEPARATE factor; finance's formula shows NO tier factor. Likely the tier is
  already baked into the per-partner-type grid rate (RateGrid HAS a partner_type
  column), so the separate multiplication DOUBLE-COUNTS. MUST CONFIRM (section 4).

## 4. BLOCKING clarifications - resolve BEFORE coding

Do not guess either; both change every number. Confirm with finance (the demo
was requested for the evening of 2026-07-06) AND validate empirically:
- **Q1 (tier)**: is the 70/85% tier already inside the "Referral Rate (from
  grid)" per partner type (=> remove the engine's separate x tier_pct), or a
  separate factor on top (=> keep it, and it multiplies the /1.18 base)?
- **Q2 (/1.18)**: confirm grid rates are GST-inclusive so gross = Net x Rate /
  1.18, and GST 18% is re-added ONLY for registered partners (non-registered
  keep the /1.18 base, no GST line).
- **EMPIRICAL RESOLVER (authoritative)**: take >=1 REAL Master Payout row with
  a known (net_premium, grid rate, partner type -> actual gross / net) and see
  which formula reproduces it to the paise. Seam (c) READ-ONLY: extract via a
  script (scripts/extract_goldens.py pattern), NEVER read the 24MB workbook into
  context; commit only de-identified golden numbers. (Session 6 noted the real
  per-policy FRONT half was #REF!/uncached - check whether any row now exposes a
  cached triple; if not, the finance confirm + a hand-computed golden stand in,
  recorded honestly.)

## 5. Engine changes (once Q1/Q2 answered)

- Front half: `gross = net_premium x (rate/100) [/ 1.18] [x tier/100 if kept]`,
  rounded HALF_UP to paise first (keep the existing rounding policy + rounding
  order; it MATCHES finance's step order). Keep the negative-value HOLD guard.
- If tier is dropped (Q1 = baked in): remove tier_pct from compute_amounts +
  calculate_for_policy; DECIDE the fate of ConfigKey.TIER_PCT / CalcConfig tier
  rows + the tier_pct_used snapshot column (keep the column for provenance = the
  grid-rate-implied tier, or retire it - propagate through models, the
  GAP-S1c constraint, serializers, tests). This is FULL-CHAIN.
- Motor (resolves GAP-S1a): stop routing motor to HOLD; implement the OD/TP
  basis matrix as CONFIG NOT CODE (a versioned basis-matrix - a new config
  surface keyed by (vehicle_category, policy_structure) -> OD|NET, mirroring
  CalcConfig versioning). Data home: Policy.product_attributes must carry
  vehicle_category + policy_structure (M1 populates them; add to the ingestion
  column-map + a normaliser). Engine: for motor, resolve basis; if basis=OD and
  od_amount is None -> HOLD ("motor OD basis but OD amount missing"), never fall
  back to net_premium (GAP-S1a: NULL od conflates n/a vs unknown). TP -> Net.
- Renewal 50/50 (GAP-S1b): NOT addressed in this finance email - STAYS deferred
  (renewal-hold routes to HOLD). Do not implement unless finance provides the
  partial-payout structure.

## 6. Seed real CalcConfig (CONFIG NOT CODE)

Seed versioned CalcConfig rows (effective month per finance), provenance note =
"Pooja Shedge email 2026-07-06":
- GST_PCT = 18
- TDS_PCT: ORGANISATION/GST-registered = 2 ; INDIVIDUAL = 1 (PROPOSAL section 5)
- TIER_PCT: ONLY if Q1 says tier is a separate factor (else do not seed / retire)
- RENEWAL_HOLD_PCT: per finance if provided (else leave; renewal stays HOLD)
Until this is seeded the engine returns only HOLDs, so seeding + the formula
land together. Add/extend a seed command (seed_reference_data or a new one).

## 7. RED/GREEN + goldens

- Update backend/core/golden_commission_cases.py: the synthetic full-chain
  cases must reflect the /1.18 (+ tier decision) + the motor basis matrix.
  RED = the OLD formula fails the new goldens; GREEN = the new engine passes.
  Show BOTH. Recalibrate any baseline in the SAME commit (GATE-TRAP).
- Real back-half anchors (session 6) may shift with /1.18 - re-derive within the
  1-paise tolerance and note it.

## 8. Full-chain propagation + downstream re-verify

- Motor now COMPUTES (was HOLD) -> recon (M4) will run its out>in check on real
  motor net_payable; re-run `manage.py recon_demo` + the recon suite to confirm
  nothing breaks. No recon code change expected (it reads net_payable).
- If tier is dropped: the tier_pct_used snapshot + CalcConfig tier + any UI/report
  label referencing tier must be reconciled (FULL-CHAIN).
- Reports/dashboards (S5, unbuilt) will consume the corrected figures.

## 9. Gates + DoD

- `python scripts/preship.py` (FULL) = 0 failed AFTER the last edit; paste it.
- `manage.py test core` green; `makemigrations --check` clean (motor data-home
  + any config model = new migration).
- engine.py: after GREEN + blessed, FREEZE via freeze_region.py + wire into
  preship; record the new frozen md5.
- DEFINITION_OF_DONE 5 steps; WORKLOG session entry; seam-(a) sign-off recorded.

## 10. If NOT doing the engine this chat

The pipeline-next alternative is **S4 Approval workflow + audit (M5+M10)** -
Pooja->Rashi->Deepak->Finance state machine, edit/reject/send-back, before/after
capture. Pure backend, models exist, NO dependency on this engine re-bless or the
finance sign-off. Read GAP-S4a first (no terminal REJECTED state on
CommissionStatus). But the engine re-bless is the higher-leverage unblock now
that finance has answered - prefer it unless Q1/Q2 are still unconfirmed.
