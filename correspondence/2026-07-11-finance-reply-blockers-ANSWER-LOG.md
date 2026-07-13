# Finance reply - consolidated blocker answers (received 2026-07-11, approved 2026-07-13) - ANSWER LOG

INBOUND analysis record. This logs what finance answered, what it settles,
and what it changes. It is NOT an outbound draft and NOTHING was sent.

- Reply to: `correspondence/2026-07-10-finance-blockers-and-clarifications-DRAFT.md`
  (sent by Tanish as a human email; the reply's structure and echoed text
  match the working-tree version with the Decision-needed boxes, so that is
  the version that went out. Send date not recorded; before 2026-07-11
  18:12 per the reply timestamp).
- From: Pooja Shedge (BeyondSure Finance), to Tanish, cc Rashi + Deepak.
- Verbatim transcription: `correspondence/2026-07-11-pooja-blocker-answers-reply.md`
  (raw md5 `f0ff9458e1a755224172709cca23d2f1`).
- APPROVAL: the mail asks Rashi to approve and instructs Tanish to proceed
  "once approved". Tanish confirmed 2026-07-13: APPROVED - the answers
  below are actionable.
- THE PRE-BLESS MEETING WAS HELD: the reply says "as discussed in the
  meeting" three times (1.1, 1.2, 1.5). Exact date not recorded;
  between the draft send and 2026-07-11 18:12. s21 BLOCKER-8 is closed.

Seams: (a) NOT touched - engine.py byte-identical, NO grid loaded, nothing
blessed or frozen this session. (b) NOTHING sent by the platform. (c) no
real commission data written; the protected drop was read-only.

---

## 1. Headline

Every Section-1 blocker is answered and approved (1.2 only by reference to
1.1 and the meeting - see its PARTIAL status). Rounding = option (b) (the
engine's current behaviour). Motor basis = the 2026-07-06 matrix, re-stated
verbatim (grid note 5 superseded). Practice beats the grid document. The
partner-type direction is pinned in writing (Type 1 = 70%, Type 2 = 85%) -
and the Regular/SAAS mystery INVERTS: SAAS is not a zero-pay commercial
model, it IS Type 2 (85%). We READ the May sheet's zero-pay SAAS rows as
historical ("the second partner type has been introduced just recently"),
but that reading is OURS, not finance's words - and the answer's two
sentences collide for exactly that population: an EXISTING partner already
labelled SAAS at 0% is simultaneously "earlier" (-> Type 1, 70%) and
"SAAS" (-> Type 2, 85%). Their disposition (0 / 70 / 85) is a named
pre-bless confirm in the follow-up. PPT 0-4 all map to the "0" column,
killing the PPT 1-4 HOLD gap. The 50/50 hold gains a NEW granularity: per
partner x quarter x SEGMENT.

What this reply does NOT close: OQ-15 (the grid-Excel authority questions -
month governance, the 4 motor Cat-A divergences, the hidden Large-Partner /
Life_Regular grids, exact-fraction vs displayed rates). The reply predates
our OQ-15 asks (the Excels landed ~3 hours before it) and does not mention
them. OQ-15 is now the ONLY written blocker between us and the grid load.
Also still open: the 50/50 release trigger (deferred to Rashi), annuity
rates (deferred to management), the Life PLUS table (may be scrapped),
declined/terrorism online flagging (management), the Partner Data sheet
(partner -> type mapping, never sent), the disposition of existing
SAAS-at-0% partners (see 1.2), the minimum-business gate (three sub-asks,
ALL unanswered: enforced or advisory; hard gate or target; assessed at
quarter end or FY end - the reply dropped draft 3.3 bullet 3 entirely),
and F4 (HDFC-other-5%, which the consolidated draft never re-asked).

---

## 2. Decision table

Status legend: CLOSED = answered in writing + approved, actionable.
PARTIAL = part answered. DEFERRED = finance explicitly parked it (named
owner). RESHAPED = the answer changes our model of the domain.

### Section 1 - the five blockers

| Item | Ledger ref | Answer | Status | Impact |
|---|---|---|---|---|
| 1.1 Partner type -> grid | OQ-10 | "all the earlier partners will be fixed as Type 1 (70%), and the new SAAS partners will be Type 2 (85%)" + "we want this to be dynamic" (more types possible; partners can move slabs) | CLOSED | Direction pinned IN WRITING + approved: TYPE_1 = 70% = the `_07_` grid = Regular = every existing partner; TYPE_2 = 85% = the `_085_` grid = SAAS = new SAAS partners. The third finance statement on the direction (2026-07-08 said the opposite; 2026-07-10 and this reply agree) and the first APPROVED in writing; agrees with PROPOSAL sec 5. DYNAMIC requirement confirmed -> partner-type assignment must be effective-dated DATA (D2 PartnerSlab), never a hardcoded enum binding. The draft's sub-ask (treat 9-July thread type labels as unconfirmed) was not answered - MOOT: rates are read from the Excel cells now, never from thread labels. |
| 1.2 Regular / SAAS | OQ-11, GAP-S1g | "This is discussed in the above question and also in the meeting." | PARTIAL / RESHAPED | The written answer is a DEFLECTION to 1.1 + a verbal meeting; by this log's own legend that cannot be CLOSED. What 1.1 does establish: Regular/SAAS is NOT a separate attribute - it IS the partner type (Regular=T1=70, SAAS=T2=85), REVERSING the s21 reading that SAAS earns zero. But sub-ask (b) ("does a SAAS partner ALWAYS earn zero?") is answered only by inference, sub-ask (c) (the Partner Data sheet) was not provided, and the "May-sheet rate=0 SAAS rows are historical" explanation is OUR construction from "the second partner type has been introduced just recently" - finance never mentioned the zero rows. WORSE, 1.1's two sentences collide for exactly the risky population: an EXISTING partner already labelled SAAS at 0% (finance's own format sheet carries one: Master Payout format Sheet1!AB3='SAAS', rate 0) is "earlier" (-> Type 1, 70%) AND "SAAS" (-> Type 2, 85%) AND currently paid 0. The Partner Data sheet cannot catch this - it supplies partner->LABEL, while the error would live in the blessed LABEL->slab rule. NAMED PRE-BLESS CONFIRM (in the follow-up): existing SAAS-at-0% partners pay 0, 70, or 85? Until it lands, the SAAS->Type-2 mapping stays OUT of any blessed surface; unknown/ambiguous type HOLDs. The structural fix stands: slabs become dynamic, effective-dated data (GAP-S1g). |
| 1.3 Motor basis | OQ-14, E1 | The 2026-07-06 matrix re-stated verbatim as a table: PVT CAR = OD Amount for Bundle/OD/Package-Comprehensive, Net for TP; Two Wheeler / Commercial Vehicle / MISD-PCV = Net Premium Amount for ALL policy types. "Don't get confused over this. Motor grids are sometimes tricky." | CLOSED | The vehicle-class matrix WINS; grid note 5 ("OD+TP pays on OD component", class-blind) is SUPERSEDED as a simplification - consistent with 1.5 (practice wins). Second WRITTEN statement of the matrix (2026-07-06, re-stated 2026-07-11), the first after we surfaced the conflict in writing. OQ-14 closes as a RULE; motor stays platform-HOLD until the matrix lands as versioned CONFIG + Policy carries vehicle type (GAP-S2g) + a grid is loaded (OQ-15). |
| 1.4 Rounding | OQ-12, A5, GAP-S1i | Option (b): "Please proceed with this approach so that we have an exact match between the Partner MIS and the consolidated Master Payout amount." (On (a): "We do this because of the limitation of Excel".) | CLOSED | Round each figure to paise = the engine's CURRENT behaviour - no engine change needed for rounding. Consequence for the bless proof: vs finance's live sheet, +/-1 paisa deltas (5 of the 7 real rows) are EXPECTED AND ACCEPTED by this decision; the cell-by-cell red-green proof re-derives expected values from the Excel rates under rounding (b), it does NOT chase the sheet's unrounded cached values. Recon vs insurer MIS is unaffected (different comparison). |
| 1.5 Grid doc vs practice | OQ-13 | "please go with what the team is currently following." (Business gives partners criteria as rules; the team generally follows the insurance companies' rules.) | CLOSED (principle) | PRACTICE IS THE SPEC. Per-row fallout: Individual-PA-5% (grid note 8) = DEAD - all PA pays its book's PA fresh/renewal row (the 07 book STORES 12%/10%, the 085 book 14.571%/12.143% which DISPLAY as 15/12; exact-vs-displayed rides on OQ-15(d) - never quote "15/12" as the rate); EMI -5pp = manual flag, exists but rarely/never applied - implement flag + (-5 absolute points, floor 0, audited), applied only when a human flags (3.4 confirms the arithmetic); 50/50 release trigger = still OPEN (3.3, Rashi); minimum-business gate = NOT settled - under practice-wins we still need one line saying what the team actually does (residual). Grid notes that contradict practice are recorded, not implemented. |

### Section 2 - product prerequisites

| Item | Ledger ref | Answer | Status | Impact |
|---|---|---|---|---|
| 2.1 PPT | D2, GAP-S2g | "the number of years for which the customer will pay premiums. 0, 1, 2, 3, or 4 will fall under the 0 PPT range." | CLOSED (band rule) / PARTIAL (source) | The PPT 1-4 no-column HOLD gap is ELIMINATED by mapping: PPT 0-4 -> the "0" band. D2 band intervals for Life PPT become [0,5), [5,6), [6,7), [7,8), [8,9), [9,10), [10,15), [15,inf). Source field not answered here, but 2.4/2.9 point at the Lead Sheet and the Master Payout format carries PPT (col R) - ingestion must map it. The draft's OTHER 2.1 field - Vehicle Type - was not answered at all; its availability rests on our own reading of the Master Payout format (col N). GAP-S2g stands for both. |
| 2.2 Annuity rates | D4 | "This will be discussed with the management." | DEFERRED (management) | No rates confirmed. NOTE: the working-tree draft still carries the s23-flagged MISATTRIBUTED annuity figures (Tata AIG credited with AXIS MAX's 1%-then-4% pattern), so the sent mail likely did too - harmless here because the answer deferred anyway. The authoritative rows are in hand (Excel Life_Grids r28-33, identical in both books): ICICI/HDFC/Tata AIG/Bajaj RP Annuity = 1% flat, renewal 0.75%; AXIS MAX = 1% at PPT 0 then 4%; SBI Life = 0% then 0.75%, renewal 1.50%. Until management confirms, annuity rows load like any other grid cell (grid = rate source) but stay on the confirm list. |
| 2.3 Age matrix | C2 | Age = "the person who is insured"; exactly 45 -> the 45-59 band; exactly 60 -> the 60-and-above band. | CLOSED (basis + boundaries) / PARTIAL (multi-insured) | Bands are [0,45), [45,60), [60,inf) on the INSURED's age (not the proposer's). Clean D2 BandScheme intervals (lower-inclusive half-open - matches the design's convention). RESIDUAL: the draft asked "proposer or ELDEST insured"; the singular answer does not pin multi-insured/family policies (family floaters exist in the real data) - one-line confirm in the follow-up; until then the resolver HOLDs multi-insured SBI/New India/United rows. The cells themselves come from the Excel (OQ-15 gates the load). |
| 2.4 HDFC variants | C3 | "All this will come in the Lead Sheet data." / the Non-Preferred (Deductibles) 15%: "It applies to both." | CLOSED (source) / PARTIAL (the "both") | The five-variant discriminator arrives as Lead Sheet columns - ingestion must capture it (GAP-S2g family; not derivable from Plan Type alone). "It applies to both" read as: both sum-assured bands AND both transaction types - a two-part question answered with one "both"; low-risk, confirm incidentally when the HDFC rows load. |
| 2.5 SME Cat A/B | F1 | "All the categories in the grid that have different names are insurance companies." PSU -> Cat B, rest -> Cat A ("only for understanding"); "Please follow the grids and assign the categories only as per the grids". | CLOSED | Cat A/B = INSURER lists, same as Motor. The PSU/private explanation is a heuristic, NOT the rule - membership comes ONLY from each grid's explicit lists. Maps 1:1 onto D2 MembershipTable/Entry. Never derive membership. |
| 2.6 Category per month/product | E3 | "Yes. We will have the categories in the monthly grids." | CLOSED | Category membership = per-product, per-month grid DATA. Validates the D2 month-versioned MembershipTable design (and the s23 observation that Chola/IFFCO Tokio/Magma differ between Motor and SME). |
| 2.7 SME >= Rs.10L | F2 | "There should be a flagging system for such cases, and we will review them before releasing the payout." | CLOSED (flag rule) / PARTIAL (basis) | Large-SME cases FLAG + human review before payout release - exactly the D2 FORCE_HOLD/flag rule shape. The premium-vs-sum-assured sub-question was NOT answered; "threshold on premium" is an inference from non-objection, mitigated by the grid's own note 3 ("INR. 10 Lakh Premium and above") - one-line confirm in the follow-up. GAP-S2i(g)'s gross-premium proxy note stands (proxy can only over-hold). |
| 2.8 Declined / terrorism | F3 | "Currently, it is manual. I will discuss with the management whether we want declined/non-declined flagging online or not." | PARTIAL / DEFERRED (management) | No data flag exists. Platform: a manual declined/terrorism flag (audited, like the EMI flag) driving FORCE_NIL; no automatic detection. Whether an online flag gets added to their process is management's call - does not block the bless. |
| 2.9 Code change | C6, GAP-S1h | "Our Lead Sheet will have this data as renewal the next time the policy is renewed." | CLOSED | Discrimination solved by the source data: plan_type 'code change' appears ONLY in the first (NIL) year; later years arrive as plain 'renewal' (pay per grid). GAP-S1h fix confirmed: normaliser captures 'code change' distinctly -> FORCE_NIL; unrecognised transaction types HOLD. |
| 2.10 TDS edges | A3, BLOCKER-5 | "2% for organisations (with or without GST)." / "1% for individuals." | CLOSED | TDS is a pure entity-type test, fully decoupled from GST registration. Engine money path already keys off `partner.tds_basis` - correct. Remaining work is OURS: the A3b label fix (`TdsBasis.ORGANISATION` label + `gst_registered` help_text) in the bless sprint. |

### Section 3 - on-record items

| Item | Ledger ref | Answer | Status | Impact |
|---|---|---|---|---|
| 3.1 Age-60+ renewals 6% | C7 | "the same 6% for both partner types. Unless explicitly mentioned otherwise, it will remain 6% for all insurers. (where categories are not mentioned in the grid)" | CLOSED | A grid-wide default: ALL insurers' health renewals at insured-age 60+ pay 6%, IDENTICAL across the 70/85 books (a designed exception to the 85/70 scaling, like Life), unless a month's grid explicitly carves out an insurer. D2: a month-versioned default/rule row, not a Care-only cell. AMBIGUOUS QUALIFIER: the closing "(where categories are not mentioned in the grid)" could instead RESTRICT the 6% default to insurers that appear WITHOUT category columns/groupings - a different guard on a money rule; one-line confirm in the follow-up before the D2 default row is authored. |
| 3.2 Life PLUS | D3 | "discussed internally on whether we need this online or whether we can scrap this part." | DEFERRED (internal) | May be scrapped. Parked; nothing built. (GAP-S1j's aggregate primitive is still needed regardless, for 3.3/G3.) |
| 3.3 50/50 hold | G2, GAP-S1j | Granularity: "Yes, per quarter and per segment" + worked example (all-renewal Health quarter -> only the Health payout holds; one fresh Health policy while in the hold list -> release the remaining Health payout). Trigger: "This will be confirmed by Rashi Ma'am." | PARTIAL / RESHAPED | NEW granularity: the hold is per partner x quarter x SEGMENT (product line) - GAP-S1j's aggregate primitive becomes partner-quarter-segment. The example DESCRIBES the any-fresh behaviour but the explicit trigger (any-fresh vs 7.5%-of-total) is DEFERRED TO RASHI - treat the example as illustrative, not pinned. Engine keeps HOLD-100% until the trigger is pinned and the aggregate layer exists. ALSO: draft 3.3 bullet 3 (the 30%-fresh/70%-renewal minimum-business test - hard gate vs advisory; assessed at quarter end vs FY end) was DROPPED by the reply entirely; both sub-asks are UNANSWERED and re-asked in the follow-up. |
| 3.4 EMI / discounted | G1 | "Correct." | CLOSED | "Lower by 5% absolute" = subtract 5 percentage points (29% -> 24%), floor 0, manual audited flag. Applied only when flagged (per 1.5 practice-wins: the flag has rarely/never been used - build it, expect it to be rare). |
| 3.5 Missed-month grid | H1 | "Carry the previous month's grid forward." | CLOSED | No grid for a month -> the previous month's grid governs. MUST be explicit, never silent: per-calc provenance records "grid of month X applied to month-Y policy" and the cycle surfaces a carried-forward banner (a client-decided default is not a guess, but it IS surfaced - NO SILENT WRONG PAYOUT). |

---

## 3. s21 blocker table - final state

| # | Blocker (s21 ANSWER-LOG sec 6) | State |
|---|---|---|
| 1 | Grid Excel | CLOSED s23 (arrived; authority caveats -> OQ-15). |
| 2 | Type direction + Regular/SAAS map | Direction CLOSED s24 (1.1, approved). The Regular/SAAS map PARTIAL: existing SAAS-at-0% partners' disposition (0 / 70 / 85 - the 1.1 sentences collide for them) + the Partner Data sheet still owed; both in the follow-up. The sheet gates the real partner load (seam (c)); the disposition line gates blessing the SAAS->Type-2 mapping. |
| 3 | Rounding + red-green proof | DECISION CLOSED s24 (1.4 = option (b), the current engine behaviour); the red-green proof itself is owed in the load+bless sprint. Proof spec: derive expecteds from Excel rates under (b); +/-1p vs the live sheet is expected. |
| 4 | Motor E1 | CLOSED s24 (1.3 - the matrix, in writing). Implementation (config + vehicle type) = bless sprint; motor HOLDs till then. |
| 5 | TDS decoupled + edge cases | Answers CLOSED s24 (2.10). The A3b label fix = our build task. |
| 6 | D4 + per-product set | MOSTLY CLOSED, with surviving partial halves: C2 (2.3 - multi-insured/eldest open), C3 (2.4 - the "both" reading to confirm at HDFC load), C7 (3.1 - the categories qualifier), D2-PPT (2.1 - band rule closed; source column + the ignored Vehicle-Type half ride on GAP-S2g), F2 (2.7 - flag closed; premium basis inferred), C6 (2.9) fully closed. OPEN: D4 annuity (management), D3 PLUS (internal, may be scrapped), F3 flag (manual for now), F4 (never re-asked), 3.3 trigger (Rashi) + the min-business sub-asks (dropped by the reply). Per the draft's own protocol: what stays unanswered HOLDs those policies, and none of these gate the bless itself. |
| 7 | D2 dimensional model built | CLOSED s22. |
| 8 | The pre-bless meeting | CLOSED - held before the reply (referenced 3x). |

THE ONE WRITTEN BLOCKER LEFT BEFORE ANY GRID LOADS: **OQ-15** (a) which
month(s) the Excels govern; (b) the 4 diverging motor Cat-A cells + the
three 85-only rows - Excel or July PDF, deliberate or stray; (c) is "Large
Partner" a real third tier and is Life_Regular in force (1.1's "more
partner types in the future" is CONSISTENT with this but does not confirm
it); (d) exact-fraction vs display-rounded rates for the bless (1.4 settled
MONEY rounding; the RATE representation is still open). Note 1.5
(practice-wins) cuts toward the LIVE Excel over the July PDF for (b) - but
that is an inference, four cells move real money, and OQ-15 requires it in
writing.

---

## 4. What we (Concord) owe next

1. OUTBOUND (drafted this session, human send):
   `correspondence/2026-07-13-finance-grid-excel-scope-followup-DRAFT.md` -
   the OQ-15 asks (incl. the 85%-only "Partner SME Grid" block found during
   s24 verification) + the Rashi release-trigger nudge + the Partner Data
   sheet + the one-line confirms (existing SAAS-at-0% disposition; F4; the
   min-business sub-asks; the 3.1 categories qualifier; eldest-insured on
   family policies; the 10L premium basis).
2. THE LOAD+BLESS SPRINT (seam (a), finance-gated, next chat once OQ-15
   answers land): Excel -> D2 loader with the GAP-S2i lint; load both books
   as DRAFT grid versions; cell-by-cell red-green proof (expecteds derived
   from the Excel rates under rounding (b)); PartnerType -> dynamic
   PartnerSlab full-chain flip + the A3b TDS label fix; motor basis matrix
   as versioned CONFIG + vehicle-type/PPT ingestion (GAP-S2g); freeze.
   Likely two sprints (loader+proof, then bless+flip+freeze).
3. NOT GATED (available while waiting): S5 outputs (M6/M7 partner MIS +
   invoices - the two format Excels are the output contract) or the
   remaining S6 screens.
