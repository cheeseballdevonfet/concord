# Sprint E7 - the 50/50 HEALTH renewal hold (executor brief)

> STATUS: AUTHORED session 64 follow-on (2026-08-04), off the WHERE/15th
> decisions - "the 15th = first payout" makes this a MUST-before-payout
> (roadmap ready-queue note). NOT YET EXECUTED. One sprint per chat; run
> AFTER ADVICE FOOT (the hold line rides the footed documents - ADVICE
> FOOT landed s65, this is NEXT).
> Grounded by a read-only recon pass re-verified first-hand at the cited
> lines (engine gate, flag write-paths, invoices footing, run_no, config
> status) - re-verify again at execution start; line numbers drift.
>
> ANSWERS RECEIVED 2026-08-05 (chat, Pooja - verbatim + analysis in
> correspondence/2026-08-05-e7-5050-chat-answers-RECEIVED.md): Q1 SETTLED
> renewal-ONLY-partner scope (grid note 9 wins); Q3 SETTLED and CORRECTS
> this brief - hold HALF OF GROSS before TDS/GST, GST+TDS then computed
> ON THE PAID HALF (filing-mismatch reason), superseding the "hold half
> the NET, statutory on full" working assumption wherever it appears
> below; Q4 SETTLED from July. Q2 release trigger PARTIAL: fresh-required
> confirmed, but health-of-fresh + portability are explicitly WITH RASHI,
> and the quarter-bound sub-question was not asked on chat - the release
> act stays unparameterized until all three land in writing. The HOLD
> side is buildable now; the RELEASE side is not.

## 0. Seam posture

- BUILDING is no-seam: model + services + tests on synthetic fixtures,
  engine byte-identical (freeze GREEN throughout), nothing sent, real DB
  untouched.
- The RULE ITSELF is seam (a): GAP-S1j-trig is classified SEAM-A in
  correspondence/2026-07-15-domain-review-ANSWER-LOG.md:175-178 ("drives
  money release"). Deepak's 2026-08-04 engine-lock sign-off covered
  rounding / rate representation / motor ONLY - it does NOT bless the
  50/50. The four questions in section 5 go to finance BEFORE the rule
  parameters are finalized; the first application to real July batches is
  a GATED act (seam (a)+(c), section 4).
- NO SILENT WRONG PAYOUT governs the fallback: if the 15th arrives with
  section-5 unanswered, July health renewals stay FULLY held (today's
  behavior at the payout layer is "pay full" - see the honesty note in
  S-0) unless finance writes "pay July renewals full". Never a silent
  default either way.

## 1. Pinned facts (verified 2026-08-04 - re-verify, do not trust prose)

- THE RULE AS WRITTEN: hold applies to the HEALTH segment ONLY; release
  trigger "Any fresh policy in that segment"; min-business gate ADVISORY
  (never suppress payout). ANSWER-LOG:38-39 + :175-180. Practice is the
  spec (WORKLOG s24 1.5): "if the partner does any fresh policy in that
  quarter, we usually release the hold payout". The ORIGINAL grid note 9
  (2026-07-08-pooja-referral-grids-reply.md:129-131) conditions the hold
  on the partner's business being ONLY renewals - a composition test the
  domain answer neither restates nor retracts. Section 5 Q1 resolves it.
- ENGINE: the only renewal money logic is engine.py:258-262 - HOLD the
  whole figure when partner.renewal_hold_flag AND tx == RENEWAL. The gate
  is INSIDE the frozen region (lines 75-364, md5-pinned), NOT
  product-scoped, and DORMANT in production: renewal_hold_flag has NO
  production write path (grep: engine read, serializer display, one test
  fixture, the initial migration - nothing sets it). Policy: do NOT edit
  the gate this sprint (freeze stays GREEN); document it dormant.
- CONFIG: ConfigKey.RENEWAL_HOLD_PCT exists (models.py:88-89), is
  resolved by the engine (engine.py:113) but consumed NOWHERE, has no
  seeded row, and is deliberately UI-unwritable
  (config_service.py:66-69 RESOLVED_UNUSED, :239-240 refusal, test
  tests_api_calc_config.py:203). This sprint promotes it to a READ +
  WRITABLE key CONSUMED BY THE PAYOUT LAYER (not the engine) and seeds
  50 - CONFIG, NOT CODE.
- MONEY SHAPE: CommissionRecord carries ONE net_payable (models.py:733)
  under the GAP-S1c all-seven-fields constraint (models.py:778-791,
  mirrored approvals.py:84-89). HOLD status = ALL money NULL. Nothing
  expresses "half now, half later" (GAP-S1b, WORKLOG:706-717).
- PAYOUT FOOTING: invoices._split (invoices.py:135-148) picks payable =
  PAYABLE_STATUSES + non-NULL net_payable; _totals (:151-160) foots the
  four batch totals in Python; generate_batch (:728-804) writes them,
  links members, renders + stores the documents, audits. An all-held
  partner is a LOUD refusal (:743-747).
- RELEASE VEHICLE EXISTS: PayoutBatch.run_no (models.py:1165-1172) -
  uniqueness (month, partner, run_no); "a mid-cycle release / correction
  run ... is run 2, 3, ..." (GAP-S5b). generate_batch hardcodes run_no=1
  (invoices.py:751); the run-2 path is unimplemented.
- POST-ENGINE MONEY PRECEDENT: the approvals EDIT override writes record
  money outside the engine with the GAP-S1c shape re-checked in code +
  full audit (approvals.py:421-443, :298-305). The engine does not have
  to be touched for money to move correctly and auditably.
- CLOBBER: calc_runs.run_cycle re-computes unprotected records
  (calc_runs.py guards approved/rejected/in-chain/batched/verified). Any
  hold DERIVED AT BATCH-GENERATE TIME (this design) has no clobber
  interaction: a record recomputed before batching simply re-derives at
  generate; a BATCHED record is already skipped by the run.
- PERIOD KEY: every payout surface is monthly (IngestionBatch.cycle_month,
  payouts.py:236-247). The quarter (Apr-Jun/Jul-Sep/Oct-Dec/Jan-Mar,
  grid-stated) exists nowhere in code. E7 slice 1 does NOT build the full
  partner-quarter aggregate (GAP-S1j's primitive) - only the hold ledger
  the 15th needs; the aggregate lands with E6/advisory later.

## 2. The design (decided by this brief)

THE HOLD IS A PAYOUT-LAYER FACT, NOT AN ENGINE FACT.

- CommissionRecord money stays the FULL computed figures (provenance:
  the engine's number is the engine's number). No GAP-S1c surgery, no
  approvals._MONEY_SHAPE_FIELDS change, no engine edit.
- New model CommissionHold: record FK (one active hold per record),
  held_amount (14,2), kind (HoldKind.RENEWAL_5050 - closed TextChoices),
  status (HoldStatus.HELD / RELEASED - closed TextChoices), batch FK
  (the run-1 batch that withheld it), released_batch FK (the run-2 batch
  that paid it, NULL until released), released_trigger (the fresh
  Policy FK evidence, NULL until released), created/released timestamps,
  notes. CheckConstraints: held_amount > 0; RELEASED requires
  released_batch + released_trigger + released_at (mirror the GAP-S1c
  discipline).
- DERIVATION (inside invoices.generate_batch, over the payable set): a
  record whose policy.product == HEALTH and whose canonical transaction
  token == RENEWAL (normalize.normalize_transaction_type over plan_type -
  the SAME single source the engine uses) gets held_amount =
  net_payable - payable_half, where payable_half = (net_payable / 2)
  quantized ROUND_HALF_UP to paise (partner-favorable on the odd paisa;
  finance can flip it in section 5). Batch total_net_payable = full net
  sum MINUS sum(held_amount); the other three totals unchanged (the hold
  is on the NET only pending section-5 Q3). The percent comes from
  RENEWAL_HOLD_PCT resolved engine-free (config_service-level resolver
  with resolve_config's latest-effective-on-or-before semantics; seeded
  50; promoted WRITABLE) - 50 is CONFIG, the mechanism is code.
- An unrecognised/blank plan_type cannot reach the split: such records
  are already HOLD at the engine (GAP-S1h) and never in the payable set.
- RELEASE: a service (not a signal) - given a partner + a qualifying
  fresh policy, release_holds() creates the run-2 supplementary batch
  (GAP-S5b) paying exactly the released held_amounts, flips the holds
  RELEASED with trigger evidence, audits. Trigger DETECTION is a
  surfaced suggestion (the service lists release-eligible holds when a
  qualifying fresh policy exists); a HUMAN executes the release
  (Finance/Admin role gate) - suggest-and-apply, per the platform rule.
  Qualifying = fresh HEALTH policy of the same partner (the answer's
  "in that segment" reading), portability NOT counted, no quarter bound
  - ALL three pending section-5 confirmation; each is one config-shaped
  constant in the service, not structure.
- DOCUMENTS + SCREENS: the payout advice + partner MIS + Invoices
  screen + Master Payout drawer show the hold LOUDLY (held amount, why,
  release condition). Presentation reclassifies nothing.

## 3. Slices (each: RED/pin -> GREEN -> full preship -> commit)

- S-0 PINS: today's truth - a HEALTH renewal record computes FULL money
  (CALCULATED), generate_batch pays it FULL, the engine flag-gate never
  fires without the flag (and the flag has no writer). HONESTY NOTE in
  the WORKLOG: until E7's gated act, the platform would pay July health
  renewals at 100% - the roadmap expectation note stands.
- S-1 MODEL: CommissionHold + HoldKind/HoldStatus choice sets +
  migration + constraints RED->GREEN. Full chain: the new sets join
  types.ts unions when a screen consumes them (S-4), never redeclared.
- S-2 WITHHOLD: the generate-time derivation + batch totals + the
  engine-free RENEWAL_HOLD_PCT resolver + seed + config_service
  promotion (WRITABLE; the U-6 screen inherits it via the existing
  history/append plumbing). Tests: split arithmetic to the paise (odd
  paisa pinned), non-health untouched, non-renewal untouched, GST/TDS
  totals untouched, all-held partner still LOUD-refuses, batch
  constraint holds.
- S-3 RELEASE: release_holds() + the run-2 supplementary batch + the
  Finance/Admin gate (HOLD_RELEASE_ROLES joins the CLAUDE.md role-gate
  list + users.permission_matrix + its tests) + audit actions
  (payout_hold_created at S-2 write, payout_hold_released here) through
  the FULL audit chain (audit.py SCOPE + types.ts AuditAction +
  auditActionMeta + the BROADENED coverage test). Release-eligibility
  listing included; NO auto-release.
- S-4 SURFACES: advice/MIS hold line (over the ADVICE FOOT layout),
  Invoices screen hold chips + release action (LEGO, in-place - the
  run-trigger precedent), drawer provenance. Frontend gates (typecheck/
  lint/vitest) on every slice touching types.ts; browser-verify on the
  THROWAWAY scratch DB per the standing method.
- S-5 WRAP: WORKLOG + roadmap + CLAUDE.md map rows + this brief stamped.

## 4. Gated acts (NOT this sprint's build; explicit sign-off each)

1. Finance's written answers to section 5 (or their written "pay July
   renewals full", which parks E7 past the 15th).
2. First real application: the July generate over real partners with
   holds deriving - seam (a)+(c), after gated acts of RUN-SITE land the
   real calculated records.
3. Any real RELEASE run - seam (a)+(c) each time until routine.

## 5. Finance asks (chat-sized; queue with/after the mapping mail)

> ANSWER STATE 2026-08-05 (see the STATUS block + the correspondence
> file): 1 ANSWERED renewal-only-partner; 2 PARTIAL (fresh-required yes;
> health-of-fresh + portability WITH RASHI; quarter-bound never asked);
> 3 ANSWERED with a CORRECTION (hold half of GROSS before TDS/GST,
> GST+TDS on the paid half); 4 ANSWERED from July.

1. SCOPE: does EVERY health renewal policy pay 50% now / 50% on release,
   or only partners whose health business that period is renewal-ONLY
   (your grid note 9 wording)? [decides the derivation predicate]
2. RELEASE: does the fresh policy have to be HEALTH? Does a portability
   case count as fresh? Is the release bound to the quarter, or does a
   fresh policy any time later release an old hold?
3. STATUTORY: we hold half the NET payable; GST and TDS stay computed on
   the full figure. Correct, or should the held half's GST/TDS also
   defer? [the advice document prints whichever you confirm]
4. START: apply from the first July payout, or from August?

## 6. Scoped OUT (deliberate)

- The full partner-quarter-segment aggregate (GAP-S1j's primitive) +
  the 30/70/7.5 advisory surfacing - a later sprint; the advisory is
  LOCK-advisory and moves no money.
- Editing/retiring the dormant engine flag-gate (engine.py:258-262) -
  inside the freeze; document dormant, revisit at the next engine
  re-bless.
- Auto-release on ingestion (the release stays a human act).
- Partner.renewal_hold_flag semantics - unused by this design; flag any
  future use as a section-5 Q1 dependency.
- Motor (platform-held), non-HEALTH products (rule is HEALTH-only).

## 7. Evidence protocol

Per slice: pinned RED (or honest GREEN-at-birth, said so) -> GREEN
pasted; full `python scripts/preship.py` exit 0 before each commit;
`makemigrations` only in S-1 and committed with its models; frontend
typecheck + lint + vitest wherever types.ts moves; freeze_region GREEN
every commit (this sprint NEVER edits engine.py); subagent output is a
CLAIM re-verified at the cited lines; no real partner name, GSTIN, or
rate in any tracked file, test, or log line.
