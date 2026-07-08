# Sprint plan - ENGINE RE-BLESS, PHASE 1: DESIGN-FIRST (seam (a), NO-BLESS)

> DONE session 20 (2026-07-09): D1 candidate formula (drop tier + config-derived
> /(1+gst%)) landed RED->GREEN behind golden fixtures + tier_pct_used retired
> full-chain; D2 design = docs/RATE_GRID_MODEL_DESIGN.md; D3 finance question set
> drafted (session-19 follow-up). NO freeze, NO grid load, NO enum flip; nothing
> sent. See WORKLOG session 20. The bless/freeze/real-grid-load is the SUBSEQUENT
> finance-gated sprint (blocked on finance's answers + verbatim sheets + the
> RATE_GRID_MODEL_DESIGN section-7 corrections). This brief is now HISTORICAL.

> Executor brief for the NEXT chat. REWRITTEN 2026-07-08 (session 19) after
> Pooja Shedge's grid reply (correspondence/2026-07-08-pooja-referral-grids-
> reply.md) resolved the tier question and delivered the two real referral-fee
> grids. The earlier version of this file scoped a "focused re-bless + freeze";
> that is SUPERSEDED. The user chose a DESIGN-FIRST, NO-BLESS sprint (Option 3)
> and adopted the email's slab mapping (Type 1 = 85%, Type 2 = 70%, OQ-10).
> One sprint per chat. Read WORKLOG section 0 + section 6 (session 19) + git
> log -3 FIRST.

## 0. Drift stamp + first step (FM-9)

- Authored at HEAD **b5ac260** (session 18 tip; re-scoped session 19).
- FIRST executor step, before anything else:
  `git diff --stat b5ac260..HEAD -- backend/core/engine.py backend/core/models.py backend/core/golden_commission_cases.py`
  ANY change to those since b5ac260 is a STOP - re-read before proceeding.
- Re-read this plan against the live code (a plan is a CLAIM until re-verified):
  re-open engine.py compute_amounts / calculate_for_policy / resolve_rate_rows
  and confirm the current behavior in section 3 still holds.
- Re-open the evidence: correspondence/2026-07-08-pooja-referral-grids-reply.md
  (email + grid transcription, [CONFIRM] flags) and the two source PDFs under
  client_data/ (protected read-only). The grid NUMBERS are authoritative there.

## 1. THE GATE - what this sprint may and may NOT do (NON-NEGOTIABLE)

This is **seam (a) BLESSED CALCULATION LOGIC** - it moves real money. The user
scoped this sprint DESIGN-FIRST specifically so NOTHING moves money on an
unconfirmed basis. Re-confirm seam-(a) go-ahead at session start (every-session
rule), then hold this line:

MAY do this sprint:
- Write the corrected engine arithmetic as a **CANDIDATE**, proven RED->GREEN
  against golden fixtures ONLY, kept behind fixtures and OUT of any real-data
  path (seam (c)).
- Author the rate-grid dimensional data-model + resolver-precedence DESIGN doc.
- Author the consolidated finance sign-off question set (section 8).

MUST NOT do this sprint (each is a subsequent, finance-gated sprint):
- NO freeze pin (scripts/freeze_region.py) on engine.py - the formula is not yet
  finance-blessed; a candidate must not be frozen.
- NO real grid load / no CalcConfig seed of production rates / no grid<->enum
  binding. NO seeding a grid against the adopted mapping until finance's verbatim
  source sheets confirm it (OQ-10 second confirmation).
- NO PartnerType enum-string relabel landed (design it; full-chain propagation).
- NO motor compute (OQ-8 stays HOLD), NO renewal-50/50 build (GAP-S1b).
- NOTHING sent externally (seam (b)); a reply to Pooja carrying the question set
  is DRAFTED here, human-sent later - not an automated platform send.

If any of the above feels necessary to finish: STOP and raise it - do not cross
the gate.

## 2. What finance has ANSWERED (verified, safe to build against as CANDIDATE)

From the 2026-07-06 formula email + the 2026-07-08 grid reply, cross-checked by a
3-lens adversarial workflow (all three money-logic claims CONFIRMED, high
confidence, code-verified - WORKLOG session 19):

- **A. Tier is BAKED INTO the per-partner-type grid.** Each partner type reads
  its OWN grid; the printed grid cell IS the final referral rate (a SELECTION by
  partner type, not a further multiply). The engine's separate `x tier_pct`
  DOUBLE-COUNTS the slab -> DROP it. (Arithmetic corroborates: Type-2 = Type-1 x
  70/85 per cell, e.g. Manipal 29 -> 24.0.)
- **B. Grid rates are GST-INCLUSIVE on net premium.** Base = net_premium x rate /
  (1 + GST%), with GST re-added only for GST-registered partners. Engine has NO
  such divisor today -> live engine is off by ~the GST factor on every record.
  The divisor MUST be derived from the configured GST% (CONFIG-NOT-CODE), never a
  hardcoded 1.18 literal.
- **C. Slab mapping (OQ-10, user-adopted): Type 1 = 85%, Type 2 = 70%.** The
  email supersedes PROPOSAL sec 5. This drives which grid a partner reads;
  binding lands only in the bless sprint after finance's sheets reconfirm.
- **Dynamic slabs.** Partner-type + its grid association must become versioned
  DATA (future slabs are config, not code). Design now, build later.
- **TDS** reconfirmed: 2% organisation/GST-registered, 1% individual.

## 3. Current engine (HEAD b5ac260) - the delta to close

engine.py `compute_amounts` (~line 184):
```
gross = net_premium x (rate/100) x (tier_pct/100)   # HAS x tier ; NO /(1+gst%)
gst   = gross x gst%   (if gst_registered, else 0.00)
final = gross + gst
tds   = gross x tds%   (on gross, before GST)
net   = final - tds
```
KEEP (matches finance): GST-on-gross-if-registered; TDS on gross before GST;
Net = (gross+GST) - TDS; per-figure HALF_UP-to-paise rounding + order.
CLOSE (candidate, this sprint):
- **G1 - divisor**: change gross base to `net_premium x (rate/100) /
  (1 + gst_pct/100)`, gst_pct from resolve_config (config-derived, not 1.18).
- **G2 - drop tier**: remove `x (tier_pct/100)` from compute_amounts +
  calculate_for_policy. RETIRE the vestigial TIER_PCT path so the double-count
  cannot re-creep: the ConfigKey.TIER_PCT resolve, the HOLD-on-missing-tier
  branch (engine.py ~243-246), and the tier_pct_used snapshot column. DECIDE per
  FULL-CHAIN: retire tier_pct_used, or repurpose it as the grid-rate-implied
  provenance only (propagate through models, the GAP-S1c money constraint /
  approvals._MONEY_SHAPE_FIELDS, serializers, tests). Land G1+G2 TOGETHER (a
  partial fix ships a plausible-but-wrong payout - the exact NO-SILENT-WRONG
  failure).

Resolver `resolve_rate_rows` (~89-101) keys on product/segment/insurer/
partner_type/effective_month and NEVER reads sum_insured_band (dead metadata in
the uniqueness key). It CANNOT express the real grids (section 4). This sprint
DESIGNS the replacement; it does not load a banded grid onto the old resolver
(that HOLD-storms or silently mis-bands).

## 4. Deliverable D2 - the dimensional grid DATA-MODEL + RESOLVER design doc

The single-scalar RateGrid cannot represent ANY of the 5 product grids (all
inventory-flagged can_represent=false). Produce a DESIGN doc (no build) covering,
per product, the rate-keying dimensions found in the real grids:

- **Health**: insurer x business_type (Fresh / Portability / Renewal;
  Portability = 0% everywhere - confirm intent) x SA-band (Rs.10L & More | Below)
  x an AGE sub-matrix (SBI/New India/United: <45 / 45-59 / >60) ; HDFC's 5
  sub-variants (Optima Secure / Other-than-OS / Non-Pref Deductibles=15% /
  Non-Pref Non-Deductibles OS / Non-Pref Non-Deductibles other) ; Personal
  Accident sub-product (Fresh/Renewal) ; Individual-PA=5% override ; Care
  renewals age60+ = 6% ; code-change 1st-yr renewal NIL.
- **Life**: (insurer + category) x Type-of-Plan (Pure Term / Savings-Investment /
  Annuity-Pension) x Premium-Paying-Term band (0/5/6/7/8/9/10-14/15+) x
  Fresh/Renewals ; PLUS the additive quarterly-premium-slab bonus (except
  renewals). (PPT matrix appears identical across T1/T2 - CONFIRM whether Life is
  tier-scaled at all.)
- **Motor**: insurer Cat A/B (needs an insurer->category membership map) x
  vehicle-type (16 rows incl. named-insurer overrides) x the OD/TP/NP rate BASIS
  (OD+TP -> OD component; TP-only -> net). Motor stays HOLD this sprint (OQ-8);
  the model must still be designed to hold it.
- **SME**: Cat A/B x segment/sub-line (PROPERTY / ENGINEERING / EMPLOYEE BENEFIT
  / LIABILITY / MARINE / MISC / Jewellers) ; named overrides (Tata AIG GMC, HDFC
  GMC, HDFC-other=5%) ; declined=NIL, terrorism=NIL, >=10L=manual-HOLD.
- **Travel**: flat per insurer list (T1=12%, T2=10%) - the only grid the current
  model already fits.

The design must specify: the dimension set + which are per-product; **override
PRECEDENCE** (named-insurer beats category; declined/terrorism NIL beats a rate;
Individual-PA beats PA row); how ambiguity/no-match routes to HOLD (never a
guess); how the EMI/discounted modifier attaches; and the ingestion label-map +
normalisers each new dimension needs (M1/M2). Keep it Postgres-compatible.

## 5. Cross-cutting rules to model in the design (from the grid notes)

- **EMI / discounted = -5% ABSOLUTE** (subtract 5 percentage points from the
  rate, e.g. 29 -> 24 ; NOT x0.95). Can drive a low rate NEGATIVE (TP-only Cat B
  2 -> -3): design a clamp-to-0 or HOLD rule (finance to direct) - NEVER a silent
  negative. Needs a policy/ingestion flag that does not exist yet (design the
  data home + the "flag missing" HOLD).
- **50/50 renewal hold** (GAP-S1b): rule now stated - 50% held until 7.5% Fresh
  business of the partner's total is achieved quarterly. Partner/quarter-level
  gate, not per-record - stays deferred to payout batching; document only.
- **FY eligibility gate**: min 30% Fresh / max 70% Renewal-Port in a FY, min
  7.5% Fresh in a quarter. Portfolio-level; deferred, document only.
- **TDS field coupling** (confirm in section 8): engine keys tds_pct on
  partner.tds_basis; the email couples 2% to org/GST-registered, 1% to
  individual. gst_registered and tds_basis are separate fields - confirm which
  governs, and the edge cases (org-not-GST-registered; GST-registered individual).
- **Rounding order** for the new /(1+gst%) intermediate must be blessed so
  per-figure paise drift vs the source sheet does not reappear (GAP-S1d).

## 6. Deliverable D1 - the CANDIDATE formula fix (RED->GREEN, no freeze)

- Implement G1 (config-derived divisor) + G2 (drop tier) together in
  compute_amounts / compute_from_gross / calculate_for_policy. Keep the
  negative-value HOLD guard; keep rounding policy + order (blessed the /(1+gst%)
  rounding point).
- Update backend/core/golden_commission_cases.py: the synthetic full-chain cases
  reflect drop-tier + /(1+gst%). RED = the OLD formula fails the NEW goldens;
  GREEN = the new engine passes. Show BOTH. Any behavior baseline recalibrates in
  the SAME commit (GATE-TRAP). Real back-half anchors (session 6) shift with
  /(1+gst%) - re-derive within the 1-paise tolerance and note it.
- Do NOT derive Type-2 rates from Type-1 x 70/85 and do NOT use the email's prose
  numbers ("~23%") in any fixture - each grid PDF cell is the sole source; the
  bless sprint loads finance's verbatim sheets.
- The candidate stays behind fixtures: no freeze, no CalcConfig production seed,
  no real Policy path. Ensure no real commission run uses the engine in the
  interim (the live ~18% + double-count error persists until the bless sprint -
  flag this to the user/ops as a standing caution).

## 7. Out of scope / deferred (explicit)

- Freeze pin; production grid loads; grid<->enum binding; PartnerType relabel /
  data-driven build; motor compute (OQ-8); renewal 50/50 (GAP-S1b) + eligibility
  gates; Life additive slab bonus + per-PPT vectors; SME peril-NIL / declined /
  insurer catch-alls / plan variants. Design where noted; build later.

## 8. Deliverable D3 - the consolidated FINANCE question set (for the bless sprint)

Author this as a ready-to-send draft (seam (b): DRAFT, human-sent later). Finance
must answer BEFORE any grid loads:
- Confirm every product grid rate is GST-inclusive on net premium; base = net x
  rate / (1+GST%); GST re-added only for registered partners; confirm a
  non-registered partner intentionally receives base-only (~15% below the
  headline grid rate).
- Confirm the printed grid cell IS the final per-type rate (tier retired from the
  money path).
- Confirm OQ-10 direction against the verbatim sheets (T1=85/T2=70) and PROVIDE
  the full T1 and T2 per-product source sheets (verbatim cells) for RED->GREEN.
- TDS: which partner field governs 1% vs 2%; the edge cases; TDS base = GST-
  exclusive gross.
- EMI/discounted -5pp: confirm absolute-subtraction; name the source flag; direct
  clamp-to-0 vs HOLD on underflow.
- Bless the rounding/quantization order for the /(1+gst%) step.
- Per-product boundaries before banded loads: SA-band inclusivity (exactly Rs.10L
  which side), age boundaries (45/60 inclusive/exclusive; which insured's age),
  insurer->Cat A/B membership + versioning, named-insurer override precedence,
  Life PPT bands + the additive quarterly-slab bonus, SME >=10L manual-HOLD
  threshold, Portability explicit 0%, code-change 1st-yr NIL, renewal rates, the
  Motor OD/TP/NP basis matrix (OQ-8), and the effective month/version each grid
  supersedes at.

## 9. Gates + DoD

- `python scripts/preship.py` (FULL) = 0 failed AFTER the last edit; paste it.
- `manage.py test core` green; the RED->GREEN candidate proof pasted (old fails
  new goldens, new passes). `makemigrations --check` clean unless the tier_pct_used
  retire/repurpose lands a migration (then generated, shown, applied).
- engine.py **NOT frozen** this sprint (candidate). freeze_region.py stays
  deferred to the bless sprint - state so explicitly in the session entry.
- D2 design doc + D3 question-set draft delivered (files in docs/ +
  correspondence/ respectively).
- DEFINITION_OF_DONE 5 steps; WORKLOG session entry; seam-(a) sign-off recorded
  (design-first: candidate only, no bless, no seam (b)/(c) crossed).

## 10. If NOT doing this sprint

The pipeline-next alternatives are all S6 UI placeholder screens (Partners,
Reports/MIS, Config-entry, Notifications) - pure frontend, no seam, no dependency
on this design. But the design-first re-bless is the higher-leverage unblock now
that finance has answered the tier question - prefer it.
